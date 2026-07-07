from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

# Anchor the dotenv lookup to apps/api/ regardless of CWD — a bare ".env"
# resolves relative to wherever the process was launched and silently no-ops.
_API_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application configuration, sourced from environment variables.

    Defaults target local development against the compose stack. Real
    environments (compose, Railway) override via env vars; a local
    ``apps/api/.env`` is honored for native runs.
    """

    model_config = SettingsConfigDict(env_file=_API_DIR / ".env", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/lifedash"
    redis_url: str = "redis://localhost:6379/0"

    # --- Auth (E1). Two modes:
    #   "local" (default): single-user app on this machine; no login. The
    #     perimeter is loopback-only port binding, and the mode is refused
    #     when ENV=production (see deps.require_user).
    #   "clerk": Clerk JWT verification + owner allowlist, for a future web
    #     deployment. The Clerk settings below then become required; endpoints
    #     fail closed (503) until they are set. See docs/setup-deploy.md.
    auth_mode: Literal["local", "clerk"] = "local"
    # Clerk instance issuer, e.g. https://your-slug.clerk.accounts.dev
    clerk_issuer: str = ""
    # Optional explicit JWKS URL; derived from the issuer when empty.
    clerk_jwks_url: str = ""
    # Comma-separated origins allowed as the token's `azp` (authorized party).
    # Empty disables the check (fine for MVP; tighten on deploy).
    clerk_authorized_parties: str = ""
    # Single-user allowlist: the only email allowed through `require_user`.
    owner_email: str = ""
    # Shared secret for system-scoped endpoints (worker -> API).
    system_api_secret: str = ""

    # --- Google Calendar connector (E3). Unset = connector disabled; the
    # connect endpoint returns 503 and the widget shows a setup hint.
    # See docs/setup-google.md for the console steps that produce these.
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/google/callback"
    # urlsafe-base64 of 32 random bytes; encrypts OAuth tokens at rest and
    # signs the OAuth state parameter. Generation command: docs/setup-google.md.
    token_encryption_key: str = ""
    # Where the OAuth callback sends the browser back to.
    web_base_url: str = "http://localhost:3000"

    @property
    def google_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def resolved_jwks_url(self) -> str:
        if self.clerk_jwks_url:
            return self.clerk_jwks_url
        return f"{self.clerk_issuer.rstrip('/')}/.well-known/jwks.json"

    @property
    def authorized_parties(self) -> tuple[str, ...]:
        return tuple(p.strip() for p in self.clerk_authorized_parties.split(",") if p.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
