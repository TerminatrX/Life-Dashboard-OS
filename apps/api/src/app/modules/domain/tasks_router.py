"""HTTP surface for tasks (E4). Owner-scoped: authenticated identity resolves
to a users row, and every operation is filtered by it — a task id belonging
to anyone else is a 404, indistinguishable from a nonexistent one."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.modules.auth.clerk import VerifiedSession
from app.modules.auth.deps import require_user
from app.modules.domain import tasks
from app.modules.domain.models import Task, User
from app.modules.domain.users import get_or_create_user

router = APIRouter(prefix="/tasks", tags=["tasks"])

SessionDep = Annotated[Session, Depends(get_session)]


def _current_user(
    session: SessionDep,
    verified: Annotated[VerifiedSession, Depends(require_user)],
) -> User:
    return get_or_create_user(session, clerk_user_id=verified.clerk_user_id, email=verified.email)


CurrentUser = Annotated[User, Depends(_current_user)]


def _get_or_404(session: Session, user: User, task_id: uuid.UUID) -> Task:
    task = tasks.get_task(session, user.id, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.get("")
def list_tasks(
    session: SessionDep, user: CurrentUser, include_done: bool = True
) -> list[tasks.TaskOut]:
    return [
        tasks.TaskOut.from_row(t)
        for t in tasks.list_tasks(session, user.id, include_done=include_done)
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_task(session: SessionDep, user: CurrentUser, data: tasks.TaskCreate) -> tasks.TaskOut:
    task = tasks.create_task(session, user.id, data)
    session.commit()
    return tasks.TaskOut.from_row(task)


@router.patch("/{task_id}")
def update_task(
    session: SessionDep, user: CurrentUser, task_id: uuid.UUID, data: tasks.TaskUpdate
) -> tasks.TaskOut:
    task = _get_or_404(session, user, task_id)
    task = tasks.update_task(session, task, data)
    session.commit()
    return tasks.TaskOut.from_row(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(session: SessionDep, user: CurrentUser, task_id: uuid.UUID) -> Response:
    task = _get_or_404(session, user, task_id)
    tasks.delete_task(session, task)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
