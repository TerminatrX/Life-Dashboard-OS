"""Schema v1 (architecture §5, MVP subset from docs/epics.md E2).

Load-bearing idea: one unified ``events`` stream for cross-domain reasoning,
plus thin domain tables for type-specific fields. The
``UNIQUE(user_id, source, source_id)`` constraint on ``events`` is what makes
every sync and backfill idempotent — it does more for "production-grade" than
any infra choice.

Deliberate choices:
- CHECK constraints over PG enums: enums make ALTERs and downgrades painful,
  and these value sets are still evolving.
- ``embedding vector(1024)`` is nullable and unused until a semantic-search
  need exists (per docs/mvp.md); the pgvector extension is enabled in the
  initial migration.
- Statuses/kinds are plain strings in the DB; API-level typing narrows them.
"""

import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Deterministic constraint names so migrations can drop what they created.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=text("now()"), nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    # "local_owner" in local mode; a real Clerk id if the app moves to the web.
    clerk_user_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    created_at: Mapped[datetime] = _created_at()


class ConnectedAccount(Base):
    __tablename__ = "connected_accounts"
    __table_args__ = (
        UniqueConstraint("user_id", "provider"),
        CheckConstraint("status IN ('active', 'reauth_required', 'disabled')", name="status"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # 'google_calendar'
    scopes: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, server_default=text("'{}'")
    )
    # AES-GCM ciphertext (E3); key lives only in the api/worker environment.
    access_token_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    refresh_token_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    sync_cursor: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # Calendar syncToken
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="active")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()


class Event(Base):
    """Unified event stream — every domain lands here plus its thin table."""

    __tablename__ = "events"
    __table_args__ = (
        # THE idempotency constraint: re-polls and backfills upsert, never dupe.
        UniqueConstraint("user_id", "source", "source_id"),
        Index("ix_events_user_occurred", "user_id", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)  # 'gcal' | 'manual' | ...
    source_id: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(50), nullable=False)  # 'meeting' | 'task' | ...
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body_text: Mapped[str | None] = mapped_column(Text)
    # `metadata` is reserved by DeclarativeBase; the column keeps the real name.
    metadata_: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB)
    embedding: Mapped[Any | None] = mapped_column(Vector(1024))  # lazy, on first semantic need
    created_at: Mapped[datetime] = _created_at()


class CalendarEvent(Base):
    __tablename__ = "calendar_events"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attendees: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    location: Mapped[str | None] = mapped_column(Text)
    recurrence_id: Mapped[str | None] = mapped_column(String(255))


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'done')", name="status"),
        CheckConstraint("priority IN ('low', 'medium', 'high')", name="priority"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="open")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(50), nullable=False, server_default="manual")
    priority: Mapped[str] = mapped_column(String(10), nullable=False, server_default="medium")
    created_at: Mapped[datetime] = _created_at()


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        CheckConstraint("trigger IN ('cron', 'user', 'event')", name="trigger"),
        CheckConstraint("status IN ('running', 'succeeded', 'failed')", name="status"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    graph_name: Mapped[str] = mapped_column(String(100), nullable=False)
    trigger: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="running")
    started_at: Mapped[datetime] = _created_at()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    input: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JSONB)  # cost budget (E5)


class Recommendation(Base):
    __tablename__ = "recommendations"
    __table_args__ = (
        CheckConstraint("horizon IN ('today', 'week')", name="horizon"),
        CheckConstraint(
            "status IN ('proposed', 'accepted', 'done', 'dismissed', 'expired')",
            name="status",
        ),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    agent_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_runs.id"), nullable=False)
    horizon: Mapped[str] = mapped_column(String(10), nullable=False, server_default="today")
    action_md: Mapped[str] = mapped_column(Text, nullable=False)
    rationale_md: Mapped[str] = mapped_column(Text, nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    # Cited event/task ids — the explainability invariant, enforced in code (E5).
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    # accept/dismiss transitions are the feedback loop the next run reads.
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="proposed")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()
