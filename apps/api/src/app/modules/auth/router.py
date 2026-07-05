"""Auth proof endpoints — the walking-skeleton surface for E1.

``/api/v1/me`` is the first user-scoped endpoint (real domain endpoints join
it in E2+); ``/internal/ping`` is what the worker's system-scoped calls will
look like from E3 on.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.modules.auth.clerk import VerifiedSession
from app.modules.auth.deps import require_system, require_user

user_router = APIRouter(tags=["auth"])
system_router = APIRouter(tags=["system"], dependencies=[Depends(require_system)])


class MeResponse(BaseModel):
    clerk_user_id: str
    email: str


@user_router.get("/me")
def me(session: Annotated[VerifiedSession, Depends(require_user)]) -> MeResponse:
    return MeResponse(clerk_user_id=session.clerk_user_id, email=session.email)


class PingResponse(BaseModel):
    status: str
    scope: str


@system_router.get("/ping")
def ping() -> PingResponse:
    return PingResponse(status="ok", scope="system")
