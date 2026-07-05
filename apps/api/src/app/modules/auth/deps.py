"""FastAPI auth dependencies.

Two scopes, per architecture §8 — never conflated:

- ``require_user``: the caller's identity. In ``AUTH_MODE=local`` (the
  default — this app currently lives on the owner's machine) every request
  is the owner; the perimeter is loopback-only port binding, and the mode is
  refused when ENV=production. In ``AUTH_MODE=clerk`` (future web deploy):
  Clerk session JWT (Bearer) + owner-email allowlist — missing/invalid
  token -> 401; valid token but not the owner -> 403.
- ``require_system``: shared-secret header for worker -> API calls.

Clerk mode and system auth fail closed: if the relevant settings are unset,
requests get 503 rather than an open endpoint.
"""

import logging
import secrets
from functools import lru_cache
from typing import Annotated

import httpx
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError

from app.core.config import Settings, get_settings
from app.modules.auth.clerk import (
    JWKSCache,
    TokenVerificationError,
    VerifiedSession,
    verify_session_token,
)

logger = logging.getLogger(__name__)

_bearer = HTTPBearer(auto_error=False)

SYSTEM_SECRET_HEADER = "X-System-Secret"

# Identity used for every request in local mode. E2's users table will key
# on this id the same way it would key on a real Clerk user id.
LOCAL_OWNER_USER_ID = "local_owner"
LOCAL_OWNER_FALLBACK_EMAIL = "owner@localhost"


@lru_cache(maxsize=4)
def _jwks_cache_for(jwks_url: str) -> JWKSCache:
    return JWKSCache(jwks_url)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def is_owner(email: str, owner_email: str) -> bool:
    """Single-user allowlist. Empty owner config means nobody passes."""
    if not email or not owner_email:
        return False
    return email.strip().lower() == owner_email.strip().lower()


def require_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> VerifiedSession:
    if settings.auth_mode == "local":
        # No token check: a local single-user app trusts loopback. Refuse the
        # mode in production so a future deploy cannot ship with auth off.
        if settings.env == "production":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AUTH_MODE=local is not permitted in production; set AUTH_MODE=clerk",
            )
        return VerifiedSession(
            clerk_user_id=LOCAL_OWNER_USER_ID,
            email=settings.owner_email or LOCAL_OWNER_FALLBACK_EMAIL,
        )

    if not settings.clerk_issuer or not settings.owner_email:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured (CLERK_ISSUER / OWNER_EMAIL)",
        )
    if credentials is None:
        raise _unauthorized("Missing bearer token")

    try:
        session = verify_session_token(
            credentials.credentials,
            jwks=_jwks_cache_for(settings.resolved_jwks_url),
            issuer=settings.clerk_issuer,
            authorized_parties=settings.authorized_parties,
        )
    except (InvalidTokenError, TokenVerificationError) as exc:
        # Log the reason (never the token) — a fleet of these after a deploy
        # usually means the Clerk email claim customization is missing.
        logger.warning("rejected session token: %s", exc)
        raise _unauthorized("Invalid session token") from exc
    except httpx.HTTPError as exc:
        logger.error("JWKS fetch failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication upstream unavailable",
        ) from exc

    if not is_owner(session.email, settings.owner_email):
        logger.warning("authenticated non-owner rejected (clerk_user_id=%s)", session.clerk_user_id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This is a single-user system",
        )
    return session


def require_system(
    settings: Annotated[Settings, Depends(get_settings)],
    x_system_secret: Annotated[str | None, Header(alias=SYSTEM_SECRET_HEADER)] = None,
) -> None:
    if not settings.system_api_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="System auth is not configured (SYSTEM_API_SECRET)",
        )
    if x_system_secret is None or not secrets.compare_digest(
        x_system_secret.encode(), settings.system_api_secret.encode()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid system secret",
        )
