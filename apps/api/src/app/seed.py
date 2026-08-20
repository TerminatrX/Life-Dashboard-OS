"""Seed the local database with the synthetic demo dataset.

    uv run python -m app.seed            # write demo data (idempotent)
    uv run python -m app.seed --clear    # remove it again

What it writes is entirely invented (``app.demo_data``): a fictional persona's
calendar and tasks, marked ``source='demo'`` so it can be told apart from —
and removed without touching — real data. This is what makes a fresh clone of
the public repository look like a working product without anyone connecting a
personal account (docs/privacy.md).

PRIVACY: log lines here carry ids and counts only. The owner's email address
is never logged, even though the owner row is created from it — seed output
lands in terminals, CI logs, screenshots and bug reports.
"""

import argparse
import logging
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import session_scope
from app.demo_data import CALENDAR_EVENTS, DEMO_SOURCE, TASKS, local_day_start
from app.modules.auth.deps import LOCAL_OWNER_FALLBACK_EMAIL, LOCAL_OWNER_USER_ID
from app.modules.domain.events import EventUpsert, upsert_event
from app.modules.domain.models import CalendarEvent, Event, Task, User

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s :: %(message)s")
logger = logging.getLogger("seed")


def _owner(session: Session) -> User:
    """The local owner row, created on first run (identity, not demo data)."""
    user = session.execute(
        select(User).where(User.clerk_user_id == LOCAL_OWNER_USER_ID)
    ).scalar_one_or_none()
    if user is not None:
        return user

    settings = get_settings()
    user = User(
        clerk_user_id=LOCAL_OWNER_USER_ID,
        email=settings.owner_email or LOCAL_OWNER_FALLBACK_EMAIL,
    )
    session.add(user)
    session.flush()  # populate user.id
    logger.info("created local owner user %s", user.id)
    return user


def _write_events(session: Session, user: User, day_start: datetime) -> int:
    for demo_event in CALENDAR_EVENTS:
        starts_at, ends_at = demo_event.window(day_start)
        event_id = upsert_event(
            session,
            EventUpsert(
                user_id=user.id,
                source=DEMO_SOURCE,
                source_id=demo_event.source_id,
                kind="meeting",
                occurred_at=starts_at,
                title=demo_event.title,
                metadata={"all_day": False, "demo": True},
            ),
        )
        session.execute(
            insert(CalendarEvent)
            .values(
                event_id=event_id,
                starts_at=starts_at,
                ends_at=ends_at,
                attendees=demo_event.attendees or None,
                location=demo_event.location,
            )
            .on_conflict_do_update(
                index_elements=[CalendarEvent.event_id],
                set_={"starts_at": starts_at, "ends_at": ends_at},
            )
        )
    return len(CALENDAR_EVENTS)


def _write_tasks(session: Session, user: User, day_start: datetime) -> int:
    # Tasks have no natural key, so demo tasks are replaced wholesale — that
    # is what keeps re-seeding idempotent instead of accumulating duplicates.
    session.execute(delete(Task).where(Task.user_id == user.id, Task.source == DEMO_SOURCE))
    session.add_all(
        Task(
            user_id=user.id,
            title=demo_task.title,
            status=demo_task.status,
            due_at=demo_task.due_at(day_start),
            source=DEMO_SOURCE,
            priority=demo_task.priority,
        )
        for demo_task in TASKS
    )
    return len(TASKS)


def _clear(session: Session, user: User) -> tuple[int, int]:
    """Remove every demo row for this user; real data is untouched."""
    events = session.scalars(
        select(Event.id).where(Event.user_id == user.id, Event.source == DEMO_SOURCE)
    ).all()
    tasks = session.scalars(
        select(Task.id).where(Task.user_id == user.id, Task.source == DEMO_SOURCE)
    ).all()
    if events:
        # calendar_events rows go with them (ON DELETE CASCADE).
        session.execute(delete(Event).where(Event.id.in_(events)))
    if tasks:
        session.execute(delete(Task).where(Task.id.in_(tasks)))
    return len(events), len(tasks)


def run(*, clear: bool = False) -> None:
    with session_scope() as session:
        user = _owner(session)
        if clear:
            events, tasks = _clear(session, user)
            logger.info("removed demo data: events=%d tasks=%d", events, tasks)
            return

        day_start = local_day_start()
        events = _write_events(session, user, day_start)
        tasks = _write_tasks(session, user, day_start)
        logger.info(
            "seeded synthetic demo data: events=%d tasks=%d source=%s", events, tasks, DEMO_SOURCE
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--clear", action="store_true", help="remove previously seeded demo rows and exit"
    )
    run(clear=parser.parse_args().clear)


if __name__ == "__main__":
    main()
