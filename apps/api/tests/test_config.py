import pytest
from pydantic_settings import SettingsConfigDict

from app.core.config import Settings


class IsolatedSettings(Settings):
    """Settings without dotenv loading, so tests only see real env vars."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def test_defaults_target_local_development(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("ENV", "DATABASE_URL", "REDIS_URL"):
        monkeypatch.delenv(var, raising=False)
    settings = IsolatedSettings()
    assert settings.env == "development"
    assert "localhost" in settings.database_url
    assert "localhost" in settings.redis_url


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "test")
    monkeypatch.setenv("REDIS_URL", "redis://elsewhere:6379/1")
    settings = IsolatedSettings()
    assert settings.env == "test"
    assert settings.redis_url == "redis://elsewhere:6379/1"
