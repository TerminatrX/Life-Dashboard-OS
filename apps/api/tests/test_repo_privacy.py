"""Tests for the public-repo tripwire (app.tools.repo_privacy).

The matcher is the privacy-relevant code path: a false negative means a
credential file can be committed without CI noticing, and a false positive
means someone disables the check.
"""

import shutil
import subprocess

import pytest

from app.tools.repo_privacy import check, dangerous_reason, tracked_files

DANGEROUS = [
    ".env",
    "apps/api/.env",
    "apps/web/.env.local",
    ".env.production",
    "client_secret_123.apps.googleusercontent.com.json",
    "credentials.json",
    "service-account-key.json",
    "token.json",
    "google_token_cache.json",
    "certs/server.pem",
    "deploy.key",
    "lifedash.db",
    "backup/lifedash.sqlite3",
    "dumps/lifedash.dump",
    "lifedash.sql.gz",
    "api.log",
    "logs/worker.log",
    "private/notes.md",
    "exports/calendar.csv",
    "backups/2026-08-19.tar",
    ".claude/settings.local.json",
    "db/seed.sql",
]

SAFE = [
    ".env.example",
    ".env.template",
    "apps/api/src/app/seed.py",
    "apps/api/migrations/versions/04c72dd3a925_initial_schema.py",
    "apps/api/migrations/versions/0002_add_index.sql",
    "packages/contracts/openapi.json",
    "docs/privacy.md",
    "apps/web/app/globals.css",
    "README.md",
]


@pytest.mark.parametrize("path", DANGEROUS)
def test_flags_private_artifacts(path: str) -> None:
    assert dangerous_reason(path) is not None


@pytest.mark.parametrize("path", SAFE)
def test_allows_project_files(path: str) -> None:
    assert dangerous_reason(path) is None


def test_check_reports_every_offender_sorted() -> None:
    findings = check(["README.md", "apps/api/.env", ".env"])
    assert [path for path, _ in findings] == [".env", "apps/api/.env"]


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
def test_this_repository_tracks_no_private_artifacts() -> None:
    """The check that actually protects us — run against the real index."""
    root = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert check(tracked_files(root)) == []
