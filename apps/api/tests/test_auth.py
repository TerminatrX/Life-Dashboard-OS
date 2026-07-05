"""E1 auth integration tests, per docs/epics.md: mocked JWKS, no network.

Clerk mode: no token -> 401, invalid/expired/wrong-issuer tokens -> 401,
valid token + non-allowlisted email -> 403, owner -> 200, and system
endpoints rejecting a missing/wrong secret.

Local mode (the default while the app lives on the owner's machine):
every request is the owner, and the mode is refused in production.
"""

import json
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict

from app.core.config import Settings, get_settings
from app.main import app
from app.modules.auth import deps
from app.modules.auth.clerk import JWKSCache

KID = "test-key-1"
ISSUER = "https://clerk.example.test"
JWKS_URL = f"{ISSUER}/.well-known/jwks.json"
OWNER_EMAIL = "owner@example.com"
SYSTEM_SECRET = "test-system-secret"

_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_PRIVATE_PEM = _PRIVATE_KEY.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
)
_JWK: dict[str, Any] = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_PRIVATE_KEY.public_key()))
_JWK.update({"kid": KID, "alg": "RS256", "use": "sig"})


class IsolatedSettings(Settings):
    """Settings without dotenv loading, so tests only see explicit values."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def _jwks_cache() -> JWKSCache:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == JWKS_URL
        return httpx.Response(200, json={"keys": [_JWK]})

    return JWKSCache(JWKS_URL, transport=httpx.MockTransport(handler))


def make_token(
    *,
    email: str | None = OWNER_EMAIL,
    issuer: str = ISSUER,
    kid: str = KID,
    expires_in: int = 60,
) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": "user_2abc",
        "iss": issuer,
        "iat": now,
        "nbf": now - 5,
        "exp": now + expires_in,
        "azp": "http://localhost:3000",
    }
    if email is not None:
        claims["email"] = email
    return jwt.encode(claims, _PRIVATE_PEM, algorithm="RS256", headers={"kid": kid})


def _configured_settings() -> Settings:
    return IsolatedSettings(
        env="test",
        auth_mode="clerk",
        clerk_issuer=ISSUER,
        owner_email=OWNER_EMAIL,
        system_api_secret=SYSTEM_SECRET,
    )


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    cache = _jwks_cache()
    monkeypatch.setattr(deps, "_jwks_cache_for", lambda url: cache)
    app.dependency_overrides[get_settings] = _configured_settings
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def unconfigured_client() -> Iterator[TestClient]:
    app.dependency_overrides[get_settings] = lambda: IsolatedSettings(env="test", auth_mode="clerk")
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def make_client() -> Iterator[Callable[[Settings], TestClient]]:
    def factory(settings: Settings) -> TestClient:
        app.dependency_overrides[get_settings] = lambda: settings
        return TestClient(app)

    yield factory
    app.dependency_overrides.clear()


@pytest.fixture
def local_client(make_client: Callable[[Settings], TestClient]) -> TestClient:
    return make_client(
        IsolatedSettings(env="test", owner_email=OWNER_EMAIL, system_api_secret=SYSTEM_SECRET)
    )


def _me(client: TestClient, token: str) -> httpx.Response:
    response: httpx.Response = client.get(
        "/api/v1/me", headers={"Authorization": f"Bearer {token}"}
    )
    return response


# --- user scope -----------------------------------------------------------


def test_no_token_is_401(client: TestClient) -> None:
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_garbage_token_is_401(client: TestClient) -> None:
    assert _me(client, "not-a-jwt").status_code == 401


def test_expired_token_is_401(client: TestClient) -> None:
    token = make_token(expires_in=-120)  # beyond clock-skew leeway
    assert _me(client, token).status_code == 401


def test_wrong_issuer_is_401(client: TestClient) -> None:
    token = make_token(issuer="https://evil.example.test")
    assert _me(client, token).status_code == 401


def test_unknown_kid_is_401(client: TestClient) -> None:
    token = make_token(kid="rotated-away")
    assert _me(client, token).status_code == 401


def test_missing_email_claim_is_401(client: TestClient) -> None:
    token = make_token(email=None)
    assert _me(client, token).status_code == 401


def test_non_owner_email_is_403(client: TestClient) -> None:
    token = make_token(email="intruder@example.com")
    assert _me(client, token).status_code == 403


def test_owner_gets_identity(client: TestClient) -> None:
    response = _me(client, make_token())
    assert response.status_code == 200
    assert response.json() == {"clerk_user_id": "user_2abc", "email": OWNER_EMAIL}


def test_owner_email_match_is_case_insensitive(client: TestClient) -> None:
    token = make_token(email=OWNER_EMAIL.upper())
    assert _me(client, token).status_code == 200


def test_unconfigured_auth_fails_closed(unconfigured_client: TestClient) -> None:
    response = _me(unconfigured_client, make_token())
    assert response.status_code == 503


# --- local mode -------------------------------------------------------------


def test_local_mode_is_the_default() -> None:
    assert IsolatedSettings(env="test").auth_mode == "local"


def test_local_mode_grants_owner_without_token(local_client: TestClient) -> None:
    response = local_client.get("/api/v1/me")
    assert response.status_code == 200
    assert response.json() == {"clerk_user_id": "local_owner", "email": OWNER_EMAIL}


def test_local_mode_falls_back_to_localhost_email(
    make_client: Callable[[Settings], TestClient],
) -> None:
    client = make_client(IsolatedSettings(env="test"))
    response = client.get("/api/v1/me")
    assert response.status_code == 200
    assert response.json()["email"] == "owner@localhost"


def test_local_mode_is_refused_in_production(
    make_client: Callable[[Settings], TestClient],
) -> None:
    client = make_client(IsolatedSettings(env="production"))
    assert client.get("/api/v1/me").status_code == 503


def test_local_mode_still_requires_system_secret(local_client: TestClient) -> None:
    assert local_client.get("/internal/ping").status_code == 401
    response = local_client.get("/internal/ping", headers={"X-System-Secret": SYSTEM_SECRET})
    assert response.status_code == 200


# --- system scope ----------------------------------------------------------


def test_system_missing_secret_is_401(client: TestClient) -> None:
    assert client.get("/internal/ping").status_code == 401


def test_system_wrong_secret_is_401(client: TestClient) -> None:
    response = client.get("/internal/ping", headers={"X-System-Secret": "wrong"})
    assert response.status_code == 401


def test_system_correct_secret_is_200(client: TestClient) -> None:
    response = client.get("/internal/ping", headers={"X-System-Secret": SYSTEM_SECRET})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "scope": "system"}


def test_system_unconfigured_fails_closed(unconfigured_client: TestClient) -> None:
    response = unconfigured_client.get("/internal/ping", headers={"X-System-Secret": ""})
    assert response.status_code == 503


# --- allowlist unit --------------------------------------------------------


@pytest.mark.parametrize(
    ("email", "owner", "expected"),
    [
        ("owner@example.com", "owner@example.com", True),
        ("OWNER@example.com", "owner@example.com", True),
        (" owner@example.com ", "owner@example.com", True),
        ("other@example.com", "owner@example.com", False),
        ("", "owner@example.com", False),
        ("owner@example.com", "", False),  # unconfigured -> nobody passes
    ],
)
def test_is_owner(email: str, owner: str, expected: bool) -> None:
    assert deps.is_owner(email, owner) is expected
