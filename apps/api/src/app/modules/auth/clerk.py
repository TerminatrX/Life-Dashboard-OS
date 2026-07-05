"""Clerk session-token verification against the instance JWKS.

Verification is deliberately strict and fails closed:

- RS256 only, signature checked against a cached JWKS key by ``kid``
- ``iss`` must match the configured Clerk issuer; ``exp``/``iat``/``sub`` required
- ``azp`` checked against configured authorized parties (when configured)
- the ``email`` claim must be present — it is what the owner allowlist keys on.
  Clerk only includes it after the one-time session-token customization
  described in docs/setup-deploy.md; a missing claim is a rejected token,
  never a pass.
"""

import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from jwt.exceptions import PyJWKError

JWKS_TTL_SECONDS = 3600
# Floor between JWKS refetches, so a flood of tokens with bogus `kid`s cannot
# turn us into a Clerk-JWKS hammering machine.
JWKS_MIN_REFRESH_SECONDS = 60
CLOCK_SKEW_LEEWAY_SECONDS = 10


class TokenVerificationError(Exception):
    """A structurally valid JWT that fails our checks (beyond PyJWT's own)."""


class UnknownKeyIdError(TokenVerificationError):
    pass


class MissingEmailClaimError(TokenVerificationError):
    pass


class UnauthorizedPartyError(TokenVerificationError):
    pass


@dataclass(frozen=True)
class VerifiedSession:
    """Identity extracted from a verified Clerk session token."""

    clerk_user_id: str
    email: str


class JWKSCache:
    """Fetches and caches Clerk's JWKS, refetching on expiry or unknown ``kid``.

    An unknown ``kid`` triggers at most one refetch per
    ``JWKS_MIN_REFRESH_SECONDS`` — that is how key rotation is picked up
    without letting attacker-chosen ``kid``s force a fetch per request.
    """

    def __init__(
        self,
        jwks_url: str,
        *,
        ttl_seconds: int = JWKS_TTL_SECONDS,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._jwks_url = jwks_url
        self._ttl = ttl_seconds
        self._transport = transport
        self._keys: dict[str, jwt.PyJWK] = {}
        self._fetched_at = 0.0
        self._lock = threading.Lock()

    def _refresh(self) -> None:
        with httpx.Client(transport=self._transport, timeout=5.0) as client:
            response = client.get(self._jwks_url)
            response.raise_for_status()
            document: Any = response.json()

        keys: dict[str, jwt.PyJWK] = {}
        for jwk_data in document.get("keys", []):
            kid = jwk_data.get("kid")
            if not kid:
                continue
            try:
                keys[kid] = jwt.PyJWK(jwk_data)
            except PyJWKError:
                continue  # skip unusable keys; others may still verify
        self._keys = keys
        self._fetched_at = time.monotonic()

    def get_signing_key(self, kid: str) -> jwt.PyJWK:
        """Return the key for ``kid``.

        Raises ``UnknownKeyIdError`` if absent after any permitted refetch, or
        ``httpx.HTTPError`` if the JWKS endpoint is unreachable.
        """
        with self._lock:
            now = time.monotonic()
            never_fetched = self._fetched_at == 0.0
            expired = now - self._fetched_at > self._ttl
            refresh_allowed = never_fetched or now - self._fetched_at > JWKS_MIN_REFRESH_SECONDS
            if (never_fetched or expired or kid not in self._keys) and refresh_allowed:
                self._refresh()
            key = self._keys.get(kid)
        if key is None:
            raise UnknownKeyIdError(f"no JWKS key with kid {kid!r}")
        return key


def verify_session_token(
    token: str,
    *,
    jwks: JWKSCache,
    issuer: str,
    authorized_parties: tuple[str, ...] = (),
) -> VerifiedSession:
    """Verify a Clerk session JWT and extract the identity we authorize on.

    Raises ``jwt.InvalidTokenError`` (signature/exp/iss/format problems),
    ``TokenVerificationError`` (our checks), or ``httpx.HTTPError``
    (JWKS unreachable).
    """
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    if not isinstance(kid, str) or not kid:
        raise UnknownKeyIdError("token header has no kid")

    signing_key = jwks.get_signing_key(kid)
    claims: dict[str, Any] = jwt.decode(
        token,
        key=signing_key.key,
        algorithms=["RS256"],
        issuer=issuer,
        leeway=CLOCK_SKEW_LEEWAY_SECONDS,
        options={"require": ["exp", "iat", "sub", "iss"]},
    )

    azp = claims.get("azp")
    if authorized_parties and azp not in authorized_parties:
        raise UnauthorizedPartyError(f"azp {azp!r} is not an authorized party")

    email = claims.get("email")
    if not isinstance(email, str) or not email:
        raise MissingEmailClaimError(
            "session token has no email claim — add the custom claim "
            '{"email": "{{user.primary_email_address}}"} in the Clerk dashboard '
            "(see docs/setup-deploy.md)"
        )

    return VerifiedSession(clerk_user_id=str(claims["sub"]), email=email)
