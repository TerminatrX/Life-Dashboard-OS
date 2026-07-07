"""Task capture (E4): the agent's second signal source after calendar.

Deliberately boring CRUD. Owner-scoping is structural: every query filters by
``user_id``, so another user's task id behaves like a nonexistent one (404) —
the API never reveals whether a foreign row exists.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.domain.models import Task

Priority = Literal["low", "medium", "high"]
Status = Literal["open", "done"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    due_at: datetime | None = None
    priority: Priority = "medium"


class TaskUpdate(BaseModel):
    """Partial update; only provided fields change."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    due_at: datetime | None = None
    priority: Priority | None = None
    status: Status | None = None
    # Distinguishes "due_at omitted" from "due_at explicitly cleared".
    clear_due_at: bool = False


class TaskOut(BaseModel):
    id: uuid.UUID
    title: str
    status: Status
    due_at: datetime | None
    priority: Priority
    source: str
    created_at: datetime

    @classmethod
    def from_row(cls, task: Task) -> "TaskOut":
        return cls.model_validate(task, from_attributes=True)


def list_tasks(session: Session, user_id: uuid.UUID, *, include_done: bool = True) -> list[Task]:
    stmt = select(Task).where(Task.user_id == user_id)
    if not include_done:
        stmt = stmt.where(Task.status == "open")
    # Open before done; then soonest due (nulls last); newest as tiebreaker.
    stmt = stmt.order_by(
        Task.status.desc(),  # 'open' > 'done' lexicographically
        Task.due_at.asc().nulls_last(),
        Task.created_at.desc(),
    )
    return list(session.execute(stmt).scalars())


def get_task(session: Session, user_id: uuid.UUID, task_id: uuid.UUID) -> Task | None:
    return session.execute(
        select(Task).where(Task.id == task_id, Task.user_id == user_id)
    ).scalar_one_or_none()


def create_task(session: Session, user_id: uuid.UUID, data: TaskCreate) -> Task:
    task = Task(
        user_id=user_id,
        title=data.title,
        due_at=data.due_at,
        priority=data.priority,
    )
    session.add(task)
    session.flush()  # populate defaults (id, status, created_at)
    return task


def update_task(session: Session, task: Task, data: TaskUpdate) -> Task:
    if data.title is not None:
        task.title = data.title
    if data.due_at is not None:
        task.due_at = data.due_at
    elif data.clear_due_at:
        task.due_at = None
    if data.priority is not None:
        task.priority = data.priority
    if data.status is not None:
        task.status = data.status
    session.flush()
    return task


def delete_task(session: Session, task: Task) -> None:
    session.delete(task)
    session.flush()
