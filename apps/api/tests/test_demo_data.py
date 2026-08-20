"""Synthetic-data invariants (docs/privacy.md).

The demo dataset ships in a public repository and is what a fresh clone —
and every screenshot — shows. These tests are the automated half of the rule
that it must be invented, never derived from the owner's real life.
"""

import re
from datetime import UTC, datetime

from app.demo_data import (
    CALENDAR_EVENTS,
    DEMO_PERSONA_EMAIL,
    DEMO_PERSONA_NAME,
    DEMO_SOURCE,
    TASKS,
    local_day_start,
)

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
# RFC 2606 reserved names: the only addresses a fixture may legitimately use.
RESERVED = re.compile(r"@(example\.(com|org|net)|[^@]*\.invalid|localhost)$", re.IGNORECASE)


def _corpus() -> str:
    parts: list[str] = [DEMO_PERSONA_NAME, DEMO_PERSONA_EMAIL]
    for event in CALENDAR_EVENTS:
        parts += [event.source_id, event.title, event.location or ""]
        parts += [value for attendee in event.attendees for value in attendee.values()]
    parts += [task.title for task in TASKS]
    return "\n".join(parts)


def test_persona_is_obviously_fictional() -> None:
    assert DEMO_PERSONA_NAME == "Alex Example"
    assert RESERVED.search(DEMO_PERSONA_EMAIL)


def test_no_addresses_outside_reserved_example_domains() -> None:
    for match in EMAIL.findall(_corpus()):
        assert RESERVED.search(match), f"{match} is not a reserved example address"


def test_no_phone_shaped_strings() -> None:
    assert not PHONE.search(_corpus())


def test_every_row_is_marked_as_demo() -> None:
    assert DEMO_SOURCE == "demo"
    for event in CALENDAR_EVENTS:
        assert event.source_id.startswith("demo-"), event.source_id


def test_event_windows_are_ordered_and_bounded() -> None:
    day_start = local_day_start(datetime(2026, 8, 19, 13, 30))
    for event in CALENDAR_EVENTS:
        starts_at, ends_at = event.window(day_start)
        assert starts_at < ends_at
        assert 0 <= event.day_offset <= 7
        assert event.duration_minutes <= 240


def test_tasks_use_schema_allowed_values() -> None:
    for task in TASKS:
        assert task.priority in {"low", "medium", "high"}
        assert task.status in {"open", "done"}
        due = task.due_at(local_day_start(datetime(2026, 8, 19)))
        assert due is None or due.tzinfo is not None


def test_local_day_start_is_midnight_and_timezone_aware() -> None:
    day_start = local_day_start(datetime(2026, 8, 19, 23, 45))
    assert (day_start.hour, day_start.minute, day_start.second) == (0, 0, 0)
    assert day_start.tzinfo is not None
    # Naive "now" is interpreted as local time, so the calendar day is kept.
    assert day_start.date() == datetime(2026, 8, 19).date()
    # An aware input keeps its own day in its own zone.
    assert local_day_start(datetime(2026, 8, 19, 12, tzinfo=UTC)).tzinfo is not None
