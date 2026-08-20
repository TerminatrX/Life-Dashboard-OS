"""Synthetic demo dataset (E2.5).

Every value here is invented. Nothing in this module may be derived from —
or resemble — the owner's real calendar, tasks, contacts, or accounts; see
``docs/privacy.md``. The persona is deliberately, obviously fictional so a
screenshot can never be mistaken for someone's actual life.

The dataset is *data*, not I/O: ``app.seed`` writes it through the same
upsert path connectors use, so demo mode exercises the real read path instead
of forking the application architecture.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

# The fictional owner of every demo runtime. Reserved-domain address per
# RFC 2606 — it can never route to a real mailbox.
DEMO_PERSONA_NAME = "Alex Example"
DEMO_PERSONA_EMAIL = "alex@example.com"

# Marks every row this module produces: makes demo data trivially separable
# from real data (`python -m app.seed --clear`) and obvious in the UI.
DEMO_SOURCE = "demo"


@dataclass(frozen=True)
class DemoCalendarEvent:
    """One synthetic meeting, positioned relative to local midnight today."""

    source_id: str
    title: str
    day_offset: int
    start_hour: int
    start_minute: int
    duration_minutes: int
    location: str | None = None
    attendees: list[dict[str, str]] = field(default_factory=list)

    def window(self, day_start: datetime) -> tuple[datetime, datetime]:
        starts_at = day_start + timedelta(
            days=self.day_offset, hours=self.start_hour, minutes=self.start_minute
        )
        return starts_at, starts_at + timedelta(minutes=self.duration_minutes)


@dataclass(frozen=True)
class DemoTask:
    """One synthetic task; ``due_day_offset`` is relative to today, None = no due date."""

    title: str
    priority: str
    due_day_offset: int | None = None
    status: str = "open"

    def due_at(self, day_start: datetime) -> datetime | None:
        if self.due_day_offset is None:
            return None
        # "Due by end of that day", matching the web quick-add's convention.
        return day_start + timedelta(days=self.due_day_offset, hours=23, minutes=59)


CALENDAR_EVENTS: tuple[DemoCalendarEvent, ...] = (
    DemoCalendarEvent(
        source_id="demo-event-standup",
        title="Team standup",
        day_offset=0,
        start_hour=9,
        start_minute=0,
        duration_minutes=15,
        location="Video call",
    ),
    DemoCalendarEvent(
        source_id="demo-event-planning",
        title="Product planning",
        day_offset=0,
        start_hour=9,
        start_minute=30,
        duration_minutes=60,
        location="Meeting room B",
        attendees=[{"display_name": "Sam Sample", "response_status": "accepted"}],
    ),
    DemoCalendarEvent(
        source_id="demo-event-gym",
        title="Gym",
        day_offset=0,
        start_hour=12,
        start_minute=0,
        duration_minutes=45,
    ),
    DemoCalendarEvent(
        source_id="demo-event-deep-work",
        title="Deep work",
        day_offset=0,
        start_hour=15,
        start_minute=0,
        duration_minutes=90,
    ),
    DemoCalendarEvent(
        source_id="demo-event-proposal-review",
        title="Review project proposal",
        day_offset=1,
        start_hour=11,
        start_minute=0,
        duration_minutes=60,
        location="Video call",
    ),
    DemoCalendarEvent(
        source_id="demo-event-retro",
        title="Sprint retrospective",
        day_offset=2,
        start_hour=16,
        start_minute=0,
        duration_minutes=45,
        location="Meeting room B",
    ),
)

TASKS: tuple[DemoTask, ...] = (
    DemoTask(title="Review project proposal", priority="high", due_day_offset=0),
    DemoTask(title="Renew vehicle registration", priority="medium", due_day_offset=3),
    DemoTask(title="Draft the weekly update", priority="medium", due_day_offset=1),
    DemoTask(title="Book a dentist appointment", priority="low"),
    DemoTask(title="Submit expense report", priority="low", due_day_offset=-1, status="done"),
)


def local_day_start(now: datetime | None = None) -> datetime:
    """Midnight today in the runtime's local timezone (aware)."""
    anchor = (now or datetime.now()).astimezone()
    return anchor.replace(hour=0, minute=0, second=0, microsecond=0)
