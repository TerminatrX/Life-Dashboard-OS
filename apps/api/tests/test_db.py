"""E2 database tests: migration cycle and upsert idempotency.

These need a real Postgres (pgvector image) and are gated behind
RUN_DB_TESTS=1 — CI provides a service container; locally, run against the
compose stack:

    docker compose up -d postgres
    $env:RUN_DB_TESTS='1'; uv run pytest tests/test_db.py

WARNING: the migration-cycle test downgrades to base — the dev database is
treated as disposable (re-seed with `python -m app.seed`).
"""

import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.domain.events import EventUpsert, upsert_event
from app.modules.domain.models import Event, User

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_DB_TESTS") != "1",
    reason="needs postgres; set RUN_DB_TESTS=1 with a reachable DATABASE_URL",
)

API_DIR = Path(__file__).resolve().parents[1]


def _alembic_config() -> Config:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    return cfg


def test_migration_cycle_up_down_up() -> None:
    """Schema must apply, fully revert, and re-apply — per docs/epics.md E2."""
    cfg = _alembic_config()
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture
def db_session() -> Iterator[Session]:
    command.upgrade(_alembic_config(), "head")
    engine = create_engine(get_settings().database_url)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def test_user(db_session: Session) -> Iterator[User]:
    marker = uuid.uuid4().hex[:12]
    user = User(clerk_user_id=f"test_{marker}", email=f"test_{marker}@example.com")
    db_session.add(user)
    db_session.commit()
    yield user
    db_session.query(Event).filter(Event.user_id == user.id).delete()
    db_session.delete(user)
    db_session.commit()


def test_upsert_is_idempotent(db_session: Session, test_user: User) -> None:
    """Same (user_id, source, source_id) twice -> one row, fields updated."""
    source_id = f"evt_{uuid.uuid4().hex[:8]}"

    first_id = upsert_event(
        db_session,
        EventUpsert(
            user_id=test_user.id,
            source="gcal",
            source_id=source_id,
            kind="meeting",
            occurred_at=datetime(2026, 7, 6, 9, 0, tzinfo=UTC),
            title="Standup",
        ),
    )
    second_id = upsert_event(
        db_session,
        EventUpsert(
            user_id=test_user.id,
            source="gcal",
            source_id=source_id,
            kind="meeting",
            occurred_at=datetime(2026, 7, 6, 9, 30, tzinfo=UTC),
            title="Standup (moved)",
        ),
    )
    db_session.commit()

    assert first_id == second_id
    count = db_session.execute(
        select(func.count())
        .select_from(Event)
        .where(Event.user_id == test_user.id, Event.source == "gcal")
    ).scalar_one()
    assert count == 1
    row = db_session.execute(select(Event).where(Event.id == first_id)).scalar_one()
    assert row.title == "Standup (moved)"
    assert row.occurred_at == datetime(2026, 7, 6, 9, 30, tzinfo=UTC)
