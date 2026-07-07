"""Google Calendar connector: OAuth flow, REST fetch, normalization.

Deliberately hand-rolled over httpx instead of google-api-python-client:
two OAuth endpoints and one events endpoint don't justify an untyped
dependency tree, and httpx.MockTransport makes every failure mode testable
offline. Read-only scope; write access does not exist in this codebase.
"""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from app.modules.ingest.base import (
    FetchResult,
    NormalizedEvent,
    ProviderApiError,
    ReauthRequiredError,
    SyncTokenExpiredError,
)

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
SCOPE = "https://www.googleapis.com/auth/calendar.readonly"

PROVIDER = "google_calendar"
SOURCE = "gcal"
BACKFILL_PAST_DAYS = 14
BACKFILL_FUTURE_DAYS = 30
STATE_MAX_AGE_SECONDS = 600
# Refresh the access token this long before it actually expires.
ACCESS_TOKEN_SLACK_SECONDS = 60


# --- OAuth ------------------------------------------------------------------


def build_authorize_url(*, client_id: str, redirect_uri: str, state: str) -> str:
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",  # we need a refresh token
        "prompt": "consent",  # re-issue the refresh token on reconnect
        "state": state,
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


@dataclass(frozen=True)
class TokenGrant:
    access_token: str
    expires_at: datetime
    refresh_token: str | None  # absent on refresh responses


def _token_request(http: httpx.Client, data: dict[str, str]) -> TokenGrant:
    response = http.post(TOKEN_URL, data=data)
    if response.status_code == 400 and response.json().get("error") == "invalid_grant":
        # Expired/revoked refresh token — weekly occurrence in testing mode.
        raise ReauthRequiredError("Google refused the grant (invalid_grant)")
    if response.status_code != 200:
        raise ProviderApiError(f"token endpoint returned {response.status_code}")
    body: dict[str, Any] = response.json()
    return TokenGrant(
        access_token=body["access_token"],
        expires_at=datetime.now(tz=UTC) + timedelta(seconds=int(body.get("expires_in", 3600))),
        refresh_token=body.get("refresh_token"),
    )


def exchange_code(
    http: httpx.Client, *, code: str, client_id: str, client_secret: str, redirect_uri: str
) -> TokenGrant:
    grant = _token_request(
        http,
        {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
        },
    )
    if not grant.refresh_token:
        raise ProviderApiError(
            "Google returned no refresh token — remove the app's access at "
            "https://myaccount.google.com/permissions and reconnect"
        )
    return grant


def refresh_access_token(
    http: httpx.Client, *, refresh_token: str, client_id: str, client_secret: str
) -> TokenGrant:
    return _token_request(
        http,
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": client_id,
            "client_secret": client_secret,
        },
    )


# --- OAuth state (CSRF): HMAC-signed, carries the user id -------------------


def make_state(user_id: str, key: bytes, *, now: float | None = None) -> str:
    ts = str(int(now if now is not None else time.time()))
    payload = f"{user_id}.{ts}"
    sig = hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}.{sig}".encode()).decode()


def verify_state(state: str, key: bytes, *, now: float | None = None) -> str:
    """Return the embedded user id, or raise ValueError (tampered/expired)."""
    try:
        user_id, ts, sig = base64.urlsafe_b64decode(state.encode()).decode().rsplit(".", 2)
    except Exception as exc:
        raise ValueError("malformed state") from exc
    expected = hmac.new(key, f"{user_id}.{ts}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise ValueError("state signature mismatch")
    age = (now if now is not None else time.time()) - int(ts)
    if age > STATE_MAX_AGE_SECONDS:
        raise ValueError("state expired")
    return user_id


# --- Fetch ------------------------------------------------------------------


class GoogleCalendarClient:
    """Events fetch against the primary calendar, pagination folded in."""

    def __init__(self, http: httpx.Client, access_token: str) -> None:
        self._http = http
        self._headers = {"Authorization": f"Bearer {access_token}"}

    def _page(self, params: dict[str, str]) -> dict[str, Any]:
        response = self._http.get(EVENTS_URL, params=params, headers=self._headers)
        if response.status_code == 410:
            raise SyncTokenExpiredError("Google invalidated the sync token")
        if response.status_code == 401:
            raise ReauthRequiredError("access token rejected mid-sync")
        if response.status_code != 200:
            raise ProviderApiError(f"events endpoint returned {response.status_code}")
        body: dict[str, Any] = response.json()
        return body

    def _fetch_all(self, base_params: dict[str, str]) -> FetchResult:
        items: list[dict[str, Any]] = []
        params = dict(base_params)
        while True:
            body = self._page(params)
            items.extend(body.get("items", []))
            page_token = body.get("nextPageToken")
            if not page_token:
                return FetchResult(items=items, next_sync_token=body.get("nextSyncToken"))
            params = dict(base_params)
            params["pageToken"] = page_token

    def fetch_window(self, *, time_min: datetime, time_max: datetime) -> FetchResult:
        """Initial backfill / full resync over a bounded window."""
        return self._fetch_all(
            {
                "singleEvents": "true",  # expand recurrences into instances
                "maxResults": "250",
                "timeMin": time_min.isoformat(),
                "timeMax": time_max.isoformat(),
            }
        )

    def fetch_incremental(self, sync_token: str) -> FetchResult:
        """Changes since the cursor; raises SyncTokenExpiredError on 410."""
        return self._fetch_all({"syncToken": sync_token, "maxResults": "250"})


def backfill_window(now: datetime | None = None) -> tuple[datetime, datetime]:
    anchor = now or datetime.now(tz=UTC)
    return (
        anchor - timedelta(days=BACKFILL_PAST_DAYS),
        anchor + timedelta(days=BACKFILL_FUTURE_DAYS),
    )


# --- Normalize --------------------------------------------------------------


def _parse_when(when: dict[str, Any] | None) -> tuple[datetime | None, bool]:
    """Google start/end object -> (aware datetime, is_all_day)."""
    if not when:
        return None, False
    if "dateTime" in when:
        return datetime.fromisoformat(when["dateTime"]), False
    if "date" in when:  # all-day: bare date, midnight UTC by convention
        return datetime.fromisoformat(when["date"]).replace(tzinfo=UTC), True
    return None, False


def normalize_event(raw: dict[str, Any]) -> NormalizedEvent | None:
    """Google event resource -> unified model; None if unusable.

    Cancelled items (deletions, in sync-token responses) arrive as thin
    stubs: id + status only — mapped to a cancellation marker.
    """
    source_id = raw.get("id")
    if not source_id:
        return None

    if raw.get("status") == "cancelled":
        return NormalizedEvent(
            source=SOURCE,
            source_id=source_id,
            kind="meeting",
            occurred_at=datetime.now(tz=UTC),  # unused for deletions
            title="",
            cancelled=True,
        )

    starts_at, all_day = _parse_when(raw.get("start"))
    ends_at, _ = _parse_when(raw.get("end"))
    if starts_at is None or ends_at is None:
        return None

    attendees = [
        {
            "email": a.get("email"),
            "display_name": a.get("displayName"),
            "response_status": a.get("responseStatus"),
        }
        for a in raw.get("attendees", [])
    ]
    return NormalizedEvent(
        source=SOURCE,
        source_id=source_id,
        kind="meeting",
        occurred_at=starts_at,
        title=raw.get("summary") or "(no title)",
        body_text=raw.get("description"),
        metadata={
            "all_day": all_day,
            "html_link": raw.get("htmlLink"),
            "event_status": raw.get("status"),
        },
        starts_at=starts_at,
        ends_at=ends_at,
        attendees=attendees or None,
        location=raw.get("location"),
        recurrence_id=raw.get("recurringEventId"),
    )


def parse_json_blob(blob: str) -> dict[str, Any]:
    """Decrypted access-token payload: {"token": ..., "expires_at": iso}."""
    parsed: dict[str, Any] = json.loads(blob)
    return parsed


def make_access_blob(grant: TokenGrant) -> str:
    return json.dumps({"token": grant.access_token, "expires_at": grant.expires_at.isoformat()})
