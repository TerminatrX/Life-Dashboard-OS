"""User row resolution for authenticated sessions.

The auth layer yields identity (clerk_user_id + email); domain rows hang off
``users.id``. Get-or-create keeps local mode zero-setup: the first API call
materializes the owner row that ``python -m app.seed`` would otherwise create.
"""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.domain.models import User


def get_or_create_user(session: Session, *, clerk_user_id: str, email: str) -> User:
    """Return the user row for this identity, creating it if absent (race-safe)."""
    stmt = (
        insert(User)
        .values(clerk_user_id=clerk_user_id, email=email)
        .on_conflict_do_nothing(index_elements=[User.clerk_user_id])
    )
    session.execute(stmt)
    return session.execute(select(User).where(User.clerk_user_id == clerk_user_id)).scalar_one()
