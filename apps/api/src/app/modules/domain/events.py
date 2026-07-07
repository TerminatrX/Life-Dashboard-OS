"""Event upserts — the write path every connector (E3+) goes through.

At-least-once delivery is safe everywhere because idempotency lives in the
``UNIQUE(user_id, source, source_id)`` constraint: replaying the same payload
updates in place instead of duplicating.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.domain.models import Event


@dataclass(frozen=True)
class EventUpsert:
    """One normalized event, keyed by (user_id, source, source_id)."""

    user_id: uuid.UUID
    source: str
    source_id: str
    kind: str
    occurred_at: datetime
    title: str
    body_text: str | None = None
    metadata: dict[str, Any] | None = None


def upsert_event(session: Session, event: EventUpsert) -> uuid.UUID:
    """Insert or update by natural key; returns the row id either way."""
    stmt = (
        insert(Event)
        .values(
            user_id=event.user_id,
            source=event.source,
            source_id=event.source_id,
            kind=event.kind,
            occurred_at=event.occurred_at,
            title=event.title,
            body_text=event.body_text,
            metadata_=event.metadata,
        )
        .on_conflict_do_update(
            index_elements=[Event.user_id, Event.source, Event.source_id],
            set_={
                "kind": event.kind,
                "occurred_at": event.occurred_at,
                "title": event.title,
                "body_text": event.body_text,
                "metadata": event.metadata,
            },
        )
        .returning(Event.id)
    )
    return session.execute(stmt).scalar_one()
