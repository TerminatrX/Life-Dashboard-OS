"""E4 tasks API tests: CRUD lifecycle + owner scoping.

DB-backed (RUN_DB_TESTS=1, like tests/test_db.py) because CRUD semantics —
defaults, constraints, scoping — live in Postgres. Runs in local auth mode:
every request resolves to the local owner, which is exactly how the deployed
(local-first) app runs.
"""

import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.main import app
from app.modules.domain.models import Task, User

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_DB_TESTS") != "1",
    reason="needs postgres; set RUN_DB_TESTS=1 with a reachable DATABASE_URL",
)

API_DIR = Path(__file__).resolve().parents[1]


class IsolatedSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


@pytest.fixture(scope="module")
def schema_at_head() -> None:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "migrations"))
    command.upgrade(cfg, "head")


@pytest.fixture
def client(schema_at_head: None) -> Iterator[TestClient]:
    app.dependency_overrides[get_settings] = lambda: IsolatedSettings(env="test")
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(IsolatedSettings(env="test").database_url)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_local_owner_tasks(db: Session, schema_at_head: None) -> Iterator[None]:
    """Task tests own the local owner's task list; start and end empty."""

    def wipe() -> None:
        owner = db.query(User).filter(User.clerk_user_id == "local_owner").one_or_none()
        if owner is not None:
            db.execute(delete(Task).where(Task.user_id == owner.id))
            db.commit()

    wipe()
    yield
    wipe()


def test_crud_lifecycle(client: TestClient) -> None:
    created = client.post(
        "/api/v1/tasks",
        json={"title": "Write E4 tests", "priority": "high", "due_at": "2026-07-07T17:00:00Z"},
    )
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "Write E4 tests"
    assert body["priority"] == "high"
    assert body["status"] == "open"
    task_id = body["id"]

    listed = client.get("/api/v1/tasks")
    assert listed.status_code == 200
    assert [t["id"] for t in listed.json()] == [task_id]

    done = client.patch(f"/api/v1/tasks/{task_id}", json={"status": "done"})
    assert done.status_code == 200
    assert done.json()["status"] == "done"

    open_only = client.get("/api/v1/tasks", params={"include_done": "false"})
    assert open_only.json() == []

    deleted = client.delete(f"/api/v1/tasks/{task_id}")
    assert deleted.status_code == 204
    assert client.get("/api/v1/tasks").json() == []


def test_validation_rejects_bad_input(client: TestClient) -> None:
    assert client.post("/api/v1/tasks", json={"title": ""}).status_code == 422
    assert (
        client.post("/api/v1/tasks", json={"title": "x", "priority": "urgent"}).status_code == 422
    )


def test_quick_add_defaults(client: TestClient) -> None:
    """Flow 3: title alone is enough — everything else defaults."""
    response = client.post("/api/v1/tasks", json={"title": "Buy milk"})
    assert response.status_code == 201
    body = response.json()
    assert body["priority"] == "medium"
    assert body["due_at"] is None
    assert body["source"] == "manual"


def test_clear_due_at(client: TestClient) -> None:
    created = client.post(
        "/api/v1/tasks", json={"title": "Dated", "due_at": "2026-07-08T09:00:00Z"}
    ).json()
    cleared = client.patch(f"/api/v1/tasks/{created['id']}", json={"clear_due_at": True})
    assert cleared.status_code == 200
    assert cleared.json()["due_at"] is None


def test_foreign_users_task_is_invisible(client: TestClient, db: Session) -> None:
    """Session user ≠ row user_id -> 404 on read, update, and delete."""
    marker = uuid.uuid4().hex[:12]
    other = User(clerk_user_id=f"other_{marker}", email=f"other_{marker}@example.com")
    db.add(other)
    db.flush()
    foreign = Task(user_id=other.id, title="Someone else's task", due_at=datetime.now(tz=UTC))
    db.add(foreign)
    db.commit()
    try:
        listed = client.get("/api/v1/tasks").json()
        assert all(t["id"] != str(foreign.id) for t in listed)
        assert (
            client.patch(f"/api/v1/tasks/{foreign.id}", json={"status": "done"}).status_code == 404
        )
        assert client.delete(f"/api/v1/tasks/{foreign.id}").status_code == 404
        assert db.get(Task, foreign.id) is not None  # untouched
    finally:
        db.execute(delete(Task).where(Task.user_id == other.id))
        db.delete(other)
        db.commit()
