"""E3 unit tests: token vault, OAuth pieces, normalization, fetch behaviors.

Everything here runs offline — Google is an httpx.MockTransport.
"""

import base64
import secrets
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from app.modules.auth.token_vault import TokenVault, VaultError
from app.modules.ingest import google_calendar as gcal
from app.modules.ingest.base import (
    ProviderApiError,
    ReauthRequiredError,
    SyncTokenExpiredError,
)

KEY = secrets.token_bytes(32)


# --- token vault ------------------------------------------------------------


def test_vault_roundtrip() -> None:
    vault = TokenVault(KEY)
    blob = vault.encrypt("refresh-token-secret")
    assert vault.decrypt(blob) == "refresh-token-secret"
    assert b"refresh-token-secret" not in blob


def test_vault_unique_nonces() -> None:
    vault = TokenVault(KEY)
    assert vault.encrypt("same") != vault.encrypt("same")


def test_vault_rejects_tampered_ciphertext() -> None:
    vault = TokenVault(KEY)
    blob = bytearray(vault.encrypt("secret"))
    blob[-1] ^= 0xFF
    with pytest.raises(VaultError):
        vault.decrypt(bytes(blob))


def test_vault_rejects_wrong_key() -> None:
    blob = TokenVault(KEY).encrypt("secret")
    with pytest.raises(VaultError):
        TokenVault(secrets.token_bytes(32)).decrypt(blob)


def test_vault_rejects_bad_key_length() -> None:
    with pytest.raises(VaultError):
        TokenVault(b"short")


# --- OAuth state ------------------------------------------------------------


def test_state_roundtrip_carries_user_id() -> None:
    state = gcal.make_state("user-123", KEY)
    assert gcal.verify_state(state, KEY) == "user-123"


def test_state_rejects_tampering() -> None:
    state = gcal.make_state("user-123", KEY)
    other = base64.urlsafe_b64decode(state.encode()).decode().replace("user-123", "user-666")
    forged = base64.urlsafe_b64encode(other.encode()).decode()
    with pytest.raises(ValueError, match="signature"):
        gcal.verify_state(forged, KEY)


def test_state_expires() -> None:
    state = gcal.make_state("user-123", KEY, now=1000.0)
    with pytest.raises(ValueError, match="expired"):
        gcal.verify_state(state, KEY, now=1000.0 + gcal.STATE_MAX_AGE_SECONDS + 1)


def test_authorize_url_requests_offline_readonly_consent() -> None:
    url = gcal.build_authorize_url(client_id="cid", redirect_uri="http://cb", state="st")
    assert "access_type=offline" in url
    assert "prompt=consent" in url
    assert "calendar.readonly" in url
    assert "client_id=cid" in url
    assert "state=st" in url


# --- normalize --------------------------------------------------------------


def test_normalize_timed_event() -> None:
    normalized = gcal.normalize_event(
        {
            "id": "evt1",
            "status": "confirmed",
            "summary": "Board call",
            "description": "Q3 numbers",
            "location": "Meet",
            "start": {"dateTime": "2026-07-07T14:00:00-05:00"},
            "end": {"dateTime": "2026-07-07T15:00:00-05:00"},
            "attendees": [{"email": "a@b.c", "responseStatus": "accepted"}],
        }
    )
    assert normalized is not None
    assert normalized.source_id == "evt1"
    assert normalized.title == "Board call"
    assert normalized.starts_at is not None and normalized.starts_at.tzinfo is not None
    assert normalized.attendees == [
        {"email": "a@b.c", "display_name": None, "response_status": "accepted"}
    ]
    assert normalized.metadata is not None and normalized.metadata["all_day"] is False


def test_normalize_all_day_event() -> None:
    normalized = gcal.normalize_event(
        {
            "id": "evt2",
            "summary": "Vacation",
            "start": {"date": "2026-07-10"},
            "end": {"date": "2026-07-11"},
        }
    )
    assert normalized is not None
    assert normalized.starts_at == datetime(2026, 7, 10, tzinfo=UTC)
    assert normalized.metadata is not None and normalized.metadata["all_day"] is True


def test_normalize_cancelled_stub_marks_deletion() -> None:
    normalized = gcal.normalize_event({"id": "evt3", "status": "cancelled"})
    assert normalized is not None
    assert normalized.cancelled is True


def test_normalize_recurring_instance_keeps_parent_id() -> None:
    normalized = gcal.normalize_event(
        {
            "id": "evt4_20260707",
            "summary": "Standup",
            "recurringEventId": "evt4",
            "start": {"dateTime": "2026-07-07T09:00:00+00:00"},
            "end": {"dateTime": "2026-07-07T09:15:00+00:00"},
        }
    )
    assert normalized is not None
    assert normalized.recurrence_id == "evt4"


def test_normalize_untitled_and_unusable() -> None:
    titled = gcal.normalize_event(
        {
            "id": "evt5",
            "start": {"dateTime": "2026-07-07T09:00:00+00:00"},
            "end": {"dateTime": "2026-07-07T10:00:00+00:00"},
        }
    )
    assert titled is not None and titled.title == "(no title)"
    assert gcal.normalize_event({"summary": "no id"}) is None
    assert gcal.normalize_event({"id": "evt6", "summary": "no times"}) is None


# --- fetch ------------------------------------------------------------------


def _client(handler: Any) -> gcal.GoogleCalendarClient:
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return gcal.GoogleCalendarClient(http, "access-token")


def test_fetch_folds_pages_and_captures_sync_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer access-token"
        if request.url.params.get("pageToken") == "p2":
            return httpx.Response(200, json={"items": [{"id": "b"}], "nextSyncToken": "tok-9"})
        return httpx.Response(200, json={"items": [{"id": "a"}], "nextPageToken": "p2"})

    result = _client(handler).fetch_window(
        time_min=datetime(2026, 6, 23, tzinfo=UTC), time_max=datetime(2026, 8, 6, tzinfo=UTC)
    )
    assert [i["id"] for i in result.items] == ["a", "b"]
    assert result.next_sync_token == "tok-9"


def test_fetch_incremental_410_raises_sync_token_expired() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(410)

    with pytest.raises(SyncTokenExpiredError):
        _client(handler).fetch_incremental("stale-token")


def test_fetch_401_raises_reauth() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    with pytest.raises(ReauthRequiredError):
        _client(handler).fetch_incremental("tok")


def test_fetch_5xx_raises_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(ProviderApiError):
        _client(handler).fetch_incremental("tok")


# --- token endpoints --------------------------------------------------------


def test_refresh_invalid_grant_raises_reauth() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "invalid_grant"})

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as http,
        pytest.raises(ReauthRequiredError),
    ):
        gcal.refresh_access_token(http, refresh_token="dead", client_id="c", client_secret="s")


def test_exchange_without_refresh_token_is_an_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"access_token": "at", "expires_in": 3600})

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as http,
        pytest.raises(ProviderApiError, match="refresh token"),
    ):
        gcal.exchange_code(http, code="c", client_id="i", client_secret="s", redirect_uri="r")
