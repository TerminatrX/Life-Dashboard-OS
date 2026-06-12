from functools import lru_cache
from pathlib import Path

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


@lru_cache
def get_settings() -> Settings:
    return Settings()
