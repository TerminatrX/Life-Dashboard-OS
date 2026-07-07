"""Google Calendar connect flow.

- GET /google/connect  (user-scoped)  -> authorize URL for the browser
- GET /google/callback (public)       -> Google redirects here; the HMAC
  state parameter — not a session — proves the request originated from our
  connect endpoint and names the user it belongs to
- GET /google/status   (user-scoped)  -> widget/banner state
"""

import base64
import logging
from datetime import datetime
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import get_session
from app.modules.auth.clerk import VerifiedSession
from app.modules.auth.deps import require_user
from app.modules.auth.token_vault import TokenVault, VaultError
from app.modules.domain.models import ConnectedAccount, User
from app.modules.domain.users import get_or_create_user
from app.modules.ingest import google_calendar as gcal
from app.modules.ingest.base import ProviderApiError, ReauthRequiredError
from app.modules.ingest.sync import sync_account

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/google", tags=["google"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _current_user(
    session: SessionDep, verified: Annotated[VerifiedSession, Depends(require_user)]
) -> User:
    return get_or_create_user(session, clerk_user_id=verified.clerk_user_id, email=verified.email)


def _state_key(settings: Settings) -> bytes:
    try:
        return base64.urlsafe_b64decode(settings.token_encryption_key)
    except Exception as exc:  # unreachable when TokenVault.from_settings passed
        raise VaultError("TOKEN_ENCRYPTION_KEY is not valid urlsafe base64") from exc


def _require_configured(settings: Settings) -> None:
    if not settings.google_configured or not settings.token_encryption_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google connector is not configured (see docs/setup-google.md)",
        )


class ConnectResponse(BaseModel):
    authorize_url: str


@router.get("/connect")
def connect(
    settings: SettingsDep, user: Annotated[User, Depends(_current_user)]
) -> ConnectResponse:
    _require_configured(settings)
    TokenVault.from_settings()  # fail fast if the key is malformed
    state = gcal.make_state(str(user.id), _state_key(settings))
    return ConnectResponse(
        authorize_url=gcal.build_authorize_url(
            client_id=settings.google_client_id,
            redirect_uri=settings.google_redirect_uri,
            state=state,
        )
    )


@router.get("/callback")
def callback(
    session: SessionDep,
    settings: SettingsDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    _require_configured(settings)
    web = settings.web_base_url.rstrip("/")
    if error or not code or not state:
        return RedirectResponse(f"{web}/?google_error={error or 'missing_code'}")

    try:
        user_id = gcal.verify_state(state, _state_key(settings))
    except ValueError as exc:
        logger.warning("rejected oauth callback: %s", exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Bad state") from exc

    vault = TokenVault.from_settings()
    try:
        with httpx.Client(timeout=15.0) as http:
            grant = gcal.exchange_code(
                http,
                code=code,
                client_id=settings.google_client_id,
                client_secret=settings.google_client_secret,
                redirect_uri=settings.google_redirect_uri,
            )
    except (ProviderApiError, ReauthRequiredError, httpx.HTTPError) as exc:
        logger.error("code exchange failed: %s", exc)
        return RedirectResponse(f"{web}/?google_error=exchange_failed")

    assert grant.refresh_token is not None  # exchange_code guarantees it
    stmt = (
        insert(ConnectedAccount)
        .values(
            user_id=user_id,
            provider=gcal.PROVIDER,
            scopes=[gcal.SCOPE],
            access_token_enc=vault.encrypt(gcal.make_access_blob(grant)),
            refresh_token_enc=vault.encrypt(grant.refresh_token),
            sync_cursor=None,
            status="active",
        )
        .on_conflict_do_update(
            index_elements=[ConnectedAccount.user_id, ConnectedAccount.provider],
            set_={
                "scopes": [gcal.SCOPE],
                "access_token_enc": vault.encrypt(gcal.make_access_blob(grant)),
                "refresh_token_enc": vault.encrypt(grant.refresh_token),
                "sync_cursor": None,  # reconnect always restarts from a backfill
                "status": "active",
            },
        )
        .returning(ConnectedAccount.id)
    )
    account_id = session.execute(stmt).scalar_one()
    session.commit()

    # Initial backfill inline so the widget has data when the browser lands
    # back on the dashboard; any failure here is retried by the 5-min poll.
    account = session.get(ConnectedAccount, account_id)
    assert account is not None
    try:
        sync_account(session, account)
    except Exception:
        logger.exception("initial backfill failed; worker poll will retry")

    return RedirectResponse(f"{web}/?connected=google")


class GoogleStatus(BaseModel):
    configured: bool
    connected: bool
    status: Literal["active", "reauth_required", "disabled"] | None = None
    last_synced_at: datetime | None = None


@router.get("/status")
def google_status(
    session: SessionDep, settings: SettingsDep, user: Annotated[User, Depends(_current_user)]
) -> GoogleStatus:
    configured = settings.google_configured and bool(settings.token_encryption_key)
    account = session.execute(
        select(ConnectedAccount).where(
            ConnectedAccount.user_id == user.id,
            ConnectedAccount.provider == gcal.PROVIDER,
        )
    ).scalar_one_or_none()
    if account is None:
        return GoogleStatus(configured=configured, connected=False)
    return GoogleStatus(
        configured=configured,
        connected=True,
        status=account.status,  # type: ignore[arg-type]
        last_synced_at=account.last_synced_at,
    )
