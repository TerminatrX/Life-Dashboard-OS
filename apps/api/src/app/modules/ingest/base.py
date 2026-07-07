"""Connector seam (architecture §7).

MVP runs poll → normalize → upsert in-process; when a second connector
arrives (Gmail, E-post-MVP), producers move onto Redis Streams and nothing
downstream changes. ``execute_action`` is deliberately absent: the MVP is
read-only end to end (docs/mvp.md acceptance criterion 5) — it returns with
the approval flow, not before.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class NormalizedEvent:
    """One provider item mapped onto the unified events model."""

    source: str
    source_id: str
    kind: str
    occurred_at: datetime
    title: str
    body_text: str | None = None
    metadata: dict[str, Any] | None = None
    # Present when the item is a calendar entry (thin domain table fields).
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    attendees: list[dict[str, Any]] | None = None
    location: str | None = None
    recurrence_id: str | None = None
    # Provider deleted/cancelled the item: remove our mirror row.
    cancelled: bool = False


@dataclass(frozen=True)
class FetchResult:
    """One complete fetch (all pages): items plus the cursor that follows it."""

    items: list[dict[str, Any]] = field(default_factory=list)
    next_sync_token: str | None = None


class SyncTokenExpiredError(Exception):
    """Provider invalidated the incremental cursor (Google: 410 Gone)."""


class ReauthRequiredError(Exception):
    """Refresh token is dead; the user must reconnect (weekly in testing mode)."""


class ProviderApiError(Exception):
    """Unexpected provider response; retried on the next poll."""
