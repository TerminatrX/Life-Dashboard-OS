"""E3 sync integration tests (RUN_DB_TESTS=1): the epic's required behaviors
against real Postgres with Google mocked at the transport layer.

- replaying the same payload creates zero new rows (idempotency)
- 410 Gone falls back to a full resync and replaces the cursor
- refresh failure -> reauth_required, sync paused, nothing raised
- a mid-pagination failure writes nothing and leaves the cursor untouched
"""

import base64
import os
import secrets
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from alembic.config import Config
from pydantic_settings import SettingsConfigDict
from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import Session

import app.core.config as config_module
import app.core.db as db_module
from app.core.config import Settings
from app.modules.auth.token_vault import TokenVault
from app.modules.domain.models import CalendarEvent, ConnectedAccount, Event, User
from app.modules.ingest import google_calendar as gcal
from app.modules.ingest.sync import sync_account

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_DB_TESTS") != "1",
    reason="needs postgres; set RUN_DB_TESTS=1 with a reachable DATABASE_URL",
)

API_DIR = Path(__file__).resolve().parents[1]
TEST_KEY = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


class IsolatedSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def _settings() -> Settings:
    return IsolatedSettings(
        env="test",
        google_client_id="test-client",
        google_client_secret="test-secret",
        token_encryption_key=TEST_KEY,
    )


@pytest.fixture(autouse=True)
def patched_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """sync.py and TokenVault read get_settings() directly (no DI); patch the
    cached accessor everywhere it was imported."""
    settings = _settings()
    for module in (config_module, db_module):
        monkeypatch.setattr(module, "get_settings", lambda: settings)
    import app.modules.auth.token_vault as vault_module
    import app.modules.ingest.sync as sync_module

    monkeypatch.setattr(vault_module, "get_settings", lambda: settings)
    monkeypatch.setattr(sync_module, "get_settings", lambda: settings)


@pytest.fixture(scope="module")
def schema_at_head() -> None:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    command.upgrade(cfg, "head")


@pytest.fixture
def db(schema_at_head: None) -> Iterator[Session]:
    engine = create_engine(_settings().database_url)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def account(db: Session) -> Iterator[ConnectedAccount]:
    marker = uuid.uuid4().hex[:12]
    user = User(clerk_user_id=f"sync_{marker}", email=f"sync_{marker}@example.com")
    db.add(user)
    db.flush()
    vault = TokenVault(base64.urlsafe_b64decode(TEST_KEY))
    row = ConnectedAccount(
        user_id=user.id,
        provider=gcal.PROVIDER,
        scopes=[gcal.SCOPE],
        refresh_token_enc=vault.encrypt("refresh-tok"),
        status="active",
    )
    db.add(row)
    db.commit()
    yield row
    db.execute(delete(Event).where(Event.user_id == user.id))
    db.delete(row)
    db.delete(user)
    db.commit()


def _event_payload(event_id: str, title: str) -> dict[str, Any]:
    return {
        "id": event_id,
        "summary": title,
        "start": {"dateTime": "2026-07-08T09:00:00+00:00"},
        "end": {"dateTime": "2026-07-08T10:00:00+00:00"},
    }


def _transport(events_responses: list[httpx.Response]) -> httpx.MockTransport:
    """Token endpoint always refreshes; events endpoint pops from the list."""
    queue = list(events_responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).startswith(gcal.TOKEN_URL):
            return httpx.Response(200, json={"access_token": "at", "expires_in": 3600})
        return queue.pop(0)

    return httpx.MockTransport(handler)


def _counts(db: Session, user_id: uuid.UUID) -> tuple[int, int]:
    events = db.execute(
        select(func.count()).select_from(Event).where(Event.user_id == user_id)
    ).scalar_one()
    cals = db.execute(
        select(func.count())
        .select_from(CalendarEvent)
        .join(Event, Event.id == CalendarEvent.event_id)
        .where(Event.user_id == user_id)
    ).scalar_one()
    return events, cals


def test_backfill_then_replay_is_idempotent(db: Session, account: ConnectedAccount) -> None:
    payload = httpx.Response(
        200,
        json={
            "items": [_event_payload("g1", "One"), _event_payload("g2", "Two")],
            "nextSyncToken": "tok-1",
        },
    )
    sync_account(db, account, transport=_transport([payload]))
    assert _counts(db, account.user_id) == (2, 2)
    assert account.sync_cursor == {"sync_token": "tok-1"}
    assert account.last_synced_at is not None

    # Same payload again (simulated 410-window replay): zero new rows.
    account.sync_cursor = None
    db.commit()
    replay = httpx.Response(
        200,
        json={
            "items": [_event_payload("g1", "One"), _event_payload("g2", "Two")],
            "nextSyncToken": "tok-2",
        },
    )
    sync_account(db, account, transport=_transport([replay]))
    assert _counts(db, account.user_id) == (2, 2)
    assert account.sync_cursor == {"sync_token": "tok-2"}


def test_incremental_cancellation_deletes_row(db: Session, account: ConnectedAccount) -> None:
    first = httpx.Response(
        200, json={"items": [_event_payload("g1", "One")], "nextSyncToken": "tok-1"}
    )
    sync_account(db, account, transport=_transport([first]))

    cancel = httpx.Response(
        200,
        json={"items": [{"id": "g1", "status": "cancelled"}], "nextSyncToken": "tok-2"},
    )
    sync_account(db, account, transport=_transport([cancel]))
    assert _counts(db, account.user_id) == (0, 0)
    assert account.sync_cursor == {"sync_token": "tok-2"}


def test_410_falls_back_to_full_resync(db: Session, account: ConnectedAccount) -> None:
    account.sync_cursor = {"sync_token": "stale"}
    db.commit()
    responses = [
        httpx.Response(410),  # incremental with stale token
        httpx.Response(
            200, json={"items": [_event_payload("g9", "Rebuilt")], "nextSyncToken": "tok-fresh"}
        ),
    ]
    sync_account(db, account, transport=_transport(responses))
    assert _counts(db, account.user_id) == (1, 1)
    assert account.sync_cursor == {"sync_token": "tok-fresh"}


def test_refresh_failure_marks_reauth_and_pauses(db: Session, account: ConnectedAccount) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).startswith(gcal.TOKEN_URL), "must not reach events API"
        return httpx.Response(400, json={"error": "invalid_grant"})

    applied = sync_account(db, account, transport=httpx.MockTransport(handler))
    assert applied == 0
    assert account.status == "reauth_required"
    assert _counts(db, account.user_id) == (0, 0)


def test_mid_pagination_failure_writes_nothing(db: Session, account: ConnectedAccount) -> None:
    account.sync_cursor = {"sync_token": "tok-old"}
    db.commit()
    responses = [
        httpx.Response(200, json={"items": [_event_payload("g5", "Page1")], "nextPageToken": "p2"}),
        httpx.Response(503),  # page 2 explodes mid-fetch
    ]
    from app.modules.ingest.base import ProviderApiError

    with pytest.raises(ProviderApiError):
        sync_account(db, account, transport=_transport(responses))
    db.rollback()
    assert _counts(db, account.user_id) == (0, 0), "no partial writes"
    db.refresh(account)
    assert account.sync_cursor == {"sync_token": "tok-old"}, "cursor untouched"
