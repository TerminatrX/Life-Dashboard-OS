"""Sync orchestration: poll → normalize → upsert, in-process (MVP).

Invariants that matter more than the code:
- All pages are fetched BEFORE anything is written; items, cursor, and
  ``last_synced_at`` then commit in one transaction. A mid-fetch failure
  writes nothing and the old cursor stands — at-least-once + idempotent
  upserts make the retry safe.
- ``ReauthRequiredError`` marks the account ``reauth_required`` and returns.
  The poll skips such accounts, so a dead refresh token costs one banner,
  not a crash loop.
- 410 Gone (expired sync token) falls back to a full window resync in the
  same run. Events deleted during a cursor gap can linger until they next
  change — accepted MVP trade-off, noted here on purpose.
"""

import logging
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import session_scope
from app.modules.auth.token_vault import TokenVault, VaultError
from app.modules.domain.events import EventUpsert, upsert_event
from app.modules.domain.models import CalendarEvent, ConnectedAccount, Event
from app.modules.ingest import google_calendar as gcal
from app.modules.ingest.base import (
    FetchResult,
    NormalizedEvent,
    ProviderApiError,
    ReauthRequiredError,
    SyncTokenExpiredError,
)

logger = logging.getLogger(__name__)


def _fresh_access_token(http: httpx.Client, vault: TokenVault, account: ConnectedAccount) -> str:
    """Decrypt the cached access token; refresh through Google if stale.

    The refreshed blob is staged on the account row and commits with the
    sync transaction — losing it on rollback merely costs one refresh.
    """
    if account.access_token_enc is not None:
        cached = gcal.parse_json_blob(vault.decrypt(account.access_token_enc))
        expires_at = datetime.fromisoformat(cached["expires_at"])
        remaining = (expires_at - datetime.now(tz=UTC)).total_seconds()
        if remaining > gcal.ACCESS_TOKEN_SLACK_SECONDS:
            return str(cached["token"])

    if account.refresh_token_enc is None:
        raise ReauthRequiredError("no refresh token stored")
    settings = get_settings()
    grant = gcal.refresh_access_token(
        http,
        refresh_token=vault.decrypt(account.refresh_token_enc),
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
    )
    account.access_token_enc = vault.encrypt(gcal.make_access_blob(grant))
    return grant.access_token


def _apply_item(session: Session, user_id: Any, normalized: NormalizedEvent) -> None:
    if normalized.cancelled:
        session.execute(
            delete(Event).where(
                Event.user_id == user_id,
                Event.source == normalized.source,
                Event.source_id == normalized.source_id,
            )
        )  # calendar_events row goes with it (ON DELETE CASCADE)
        return

    event_id = upsert_event(
        session,
        EventUpsert(
            user_id=user_id,
            source=normalized.source,
            source_id=normalized.source_id,
            kind=normalized.kind,
            occurred_at=normalized.occurred_at,
            title=normalized.title,
            body_text=normalized.body_text,
            metadata=normalized.metadata,
        ),
    )
    assert normalized.starts_at is not None and normalized.ends_at is not None
    stmt = (
        insert(CalendarEvent)
        .values(
            event_id=event_id,
            starts_at=normalized.starts_at,
            ends_at=normalized.ends_at,
            attendees=normalized.attendees,
            location=normalized.location,
            recurrence_id=normalized.recurrence_id,
        )
        .on_conflict_do_update(
            index_elements=[CalendarEvent.event_id],
            set_={
                "starts_at": normalized.starts_at,
                "ends_at": normalized.ends_at,
                "attendees": normalized.attendees,
                "location": normalized.location,
                "recurrence_id": normalized.recurrence_id,
            },
        )
    )
    session.execute(stmt)


def _fetch(client: gcal.GoogleCalendarClient, sync_token: str | None) -> FetchResult:
    if sync_token:
        try:
            return client.fetch_incremental(sync_token)
        except SyncTokenExpiredError:
            logger.info("sync token expired; falling back to full resync")
    time_min, time_max = gcal.backfill_window()
    return client.fetch_window(time_min=time_min, time_max=time_max)


def sync_account(
    session: Session,
    account: ConnectedAccount,
    *,
    transport: httpx.BaseTransport | None = None,
) -> int:
    """Sync one account; returns items applied. Marks reauth instead of raising."""
    vault = TokenVault.from_settings()
    try:
        with httpx.Client(transport=transport, timeout=15.0) as http:
            access_token = _fresh_access_token(http, vault, account)
            client = gcal.GoogleCalendarClient(http, access_token)
            cursor = (account.sync_cursor or {}).get("sync_token")
            result = _fetch(client, cursor)
    except ReauthRequiredError as exc:
        session.rollback()
        account.status = "reauth_required"
        session.commit()
        logger.warning("account %s needs reconnect: %s", account.id, exc)
        return 0

    applied = 0
    for raw in result.items:
        normalized = gcal.normalize_event(raw)
        if normalized is None:
            continue
        _apply_item(session, account.user_id, normalized)
        applied += 1

    account.sync_cursor = {"sync_token": result.next_sync_token}
    account.last_synced_at = datetime.now(tz=UTC)
    account.status = "active"
    session.commit()
    logger.info("synced account %s: %d items", account.id, applied)
    return applied


def sync_all_accounts(*, transport: httpx.BaseTransport | None = None) -> int:
    """Poll entrypoint (worker, every 5 min). Per-account failures never
    escape: one bad account must not stall the others or kill the scheduler."""
    settings = get_settings()
    if not settings.google_configured:
        logger.debug("google connector not configured; nothing to sync")
        return 0

    synced = 0
    with session_scope() as session:
        accounts = list(
            session.execute(
                select(ConnectedAccount).where(
                    ConnectedAccount.provider == gcal.PROVIDER,
                    ConnectedAccount.status == "active",
                )
            ).scalars()
        )
        for account in accounts:
            try:
                sync_account(session, account, transport=transport)
                synced += 1
            except (ProviderApiError, VaultError, httpx.HTTPError) as exc:
                session.rollback()
                logger.error("sync failed for account %s (will retry): %s", account.id, exc)
    return synced
