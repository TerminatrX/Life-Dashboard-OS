"""Seed behaviour: idempotent synthetic data, and no personal data in logs.

DB-backed (RUN_DB_TESTS=1, like tests/test_db.py). The logging assertion is
the privacy-relevant one: seed output lands in terminals, CI logs and
screenshots, so the owner's email must never appear there even though the
owner row is created from it (docs/privacy.md).
"""

import logging
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from pydantic_settings import SettingsConfigDict
from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import Session

from app import seed
from app.core.config import Settings
from app.demo_data import CALENDAR_EVENTS, DEMO_SOURCE, TASKS
from app.modules.auth.deps import LOCAL_OWNER_USER_ID
from app.modules.domain.models import CalendarEvent, ConnectedAccount, Event, Task, User

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_DB_TESTS") != "1",
    reason="needs postgres; set RUN_DB_TESTS=1 with a reachable DATABASE_URL",
)

API_DIR = Path(__file__).resolve().parents[1]

# A value that exists only in this test: if it ever shows up in log output, an
# owner's real address would have too.
CANARY_EMAIL = "privacy-canary@example.com"


class IsolatedSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


@pytest.fixture(scope="module")
def schema_at_head() -> None:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    command.upgrade(cfg, "head")


@pytest.fixture
def db(schema_at_head: None) -> Iterator[Session]:
    engine = create_engine(IsolatedSettings(env="test").database_url)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def without_owner(db: Session) -> Iterator[None]:
    """Start from no owner row so the create path (and its logging) is hit."""

    def purge() -> None:
        user = db.execute(
            select(User).where(User.clerk_user_id == LOCAL_OWNER_USER_ID)
        ).scalar_one_or_none()
        if user is None:
            return
        db.execute(delete(Task).where(Task.user_id == user.id))
        db.execute(delete(Event).where(Event.user_id == user.id))
        db.execute(delete(ConnectedAccount).where(ConnectedAccount.user_id == user.id))
        db.execute(delete(User).where(User.id == user.id))
        db.commit()

    purge()
    yield
    purge()


@pytest.fixture
def owner_email(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seed, "get_settings", lambda: IsolatedSettings(owner_email=CANARY_EMAIL))


def _demo_counts(db: Session, user_id: uuid.UUID) -> tuple[int, int]:
    events = db.execute(
        select(func.count())
        .select_from(Event)
        .where(Event.user_id == user_id, Event.source == DEMO_SOURCE)
    ).scalar_one()
    tasks = db.execute(
        select(func.count())
        .select_from(Task)
        .where(Task.user_id == user_id, Task.source == DEMO_SOURCE)
    ).scalar_one()
    return events, tasks


def _owner_id(db: Session) -> uuid.UUID:
    return db.execute(select(User.id).where(User.clerk_user_id == LOCAL_OWNER_USER_ID)).scalar_one()


def test_seed_writes_the_synthetic_dataset(
    db: Session, without_owner: None, owner_email: None
) -> None:
    seed.run()

    user_id = _owner_id(db)
    assert _demo_counts(db, user_id) == (len(CALENDAR_EVENTS), len(TASKS))
    calendar_rows = db.execute(
        select(func.count())
        .select_from(CalendarEvent)
        .join(Event, Event.id == CalendarEvent.event_id)
        .where(Event.user_id == user_id, Event.source == DEMO_SOURCE)
    ).scalar_one()
    assert calendar_rows == len(CALENDAR_EVENTS)


def test_seed_is_idempotent(db: Session, without_owner: None, owner_email: None) -> None:
    seed.run()
    seed.run()
    assert _demo_counts(db, _owner_id(db)) == (len(CALENDAR_EVENTS), len(TASKS))


def test_clear_removes_only_demo_rows(db: Session, without_owner: None, owner_email: None) -> None:
    seed.run()
    user_id = _owner_id(db)
    db.add(Task(user_id=user_id, title="Real task", source="manual", priority="low"))
    db.commit()

    seed.run(clear=True)

    assert _demo_counts(db, user_id) == (0, 0)
    remaining = db.execute(select(Task.title).where(Task.user_id == user_id)).scalars().all()
    assert remaining == ["Real task"]
    db.execute(delete(Task).where(Task.user_id == user_id))
    db.commit()


def test_seed_never_logs_an_email_address(
    db: Session,
    without_owner: None,
    owner_email: None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # The schema fixture runs alembic in-process, and alembic's
    # fileConfig(disable_existing_loggers=True) switches off every logger
    # created at import time — including this one. Real runs are separate
    # processes; re-enable it so there is something to assert on.
    seed.logger.disabled = False

    with caplog.at_level(logging.DEBUG, logger="seed"):
        seed.run()

    # The row is created from the configured owner email …
    assert (
        db.execute(select(User.email).where(User.clerk_user_id == LOCAL_OWNER_USER_ID)).scalar_one()
        == CANARY_EMAIL
    )
    # … but nothing about it reaches the logs.
    output = "\n".join(record.getMessage() for record in caplog.records)
    assert CANARY_EMAIL not in output
    assert "@" not in output
    assert "seeded synthetic demo data" in output
