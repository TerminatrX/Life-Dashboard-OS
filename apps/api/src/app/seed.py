"""Dev seed: the local owner user plus one demo event.

Idempotent — safe to run repeatedly (`uv run python -m app.seed` or
`pnpm seed` from the repo root). Proves the E2 walking skeleton: a seeded
event must render through the web RSC read path.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.core.db import session_scope
from app.modules.auth.deps import LOCAL_OWNER_FALLBACK_EMAIL, LOCAL_OWNER_USER_ID
from app.modules.domain.events import EventUpsert, upsert_event
from app.modules.domain.models import CalendarEvent, User

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s :: %(message)s")
logger = logging.getLogger("seed")


def run() -> None:
    settings = get_settings()
    with session_scope() as session:
        user = session.execute(
            select(User).where(User.clerk_user_id == LOCAL_OWNER_USER_ID)
        ).scalar_one_or_none()
        if user is None:
            user = User(
                clerk_user_id=LOCAL_OWNER_USER_ID,
                email=settings.owner_email or LOCAL_OWNER_FALLBACK_EMAIL,
            )
            session.add(user)
            session.flush()  # populate user.id
            logger.info("created local owner user %s (%s)", user.id, user.email)
        else:
            logger.info("local owner user already exists: %s", user.id)

        event_id = upsert_event(
            session,
            EventUpsert(
                user_id=user.id,
                source="manual",
                source_id="seed-demo-1",
                kind="note",
                occurred_at=datetime.now(tz=UTC),
                title="Demo event — E2 data foundation is wired",
                body_text="Seeded by `python -m app.seed`; replaced by real data in E3/E4.",
            ),
        )
        logger.info("seed event upserted: %s", event_id)

        # Demo calendar entry so the calendar widget renders before Google
        # Calendar is connected (real entries arrive via the E3 sync).
        starts_at = datetime.now(tz=UTC) + timedelta(hours=2)
        meeting_id = upsert_event(
            session,
            EventUpsert(
                user_id=user.id,
                source="manual",
                source_id="seed-demo-meeting-1",
                kind="meeting",
                occurred_at=starts_at,
                title="Demo meeting — connect Google Calendar for real ones",
                metadata={"all_day": False},
            ),
        )
        session.execute(
            insert(CalendarEvent)
            .values(
                event_id=meeting_id,
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=1),
                location="Life Dashboard OS",
            )
            .on_conflict_do_update(
                index_elements=[CalendarEvent.event_id],
                set_={"starts_at": starts_at, "ends_at": starts_at + timedelta(hours=1)},
            )
        )
        logger.info("seed calendar entry upserted: %s", meeting_id)


if __name__ == "__main__":
    run()
