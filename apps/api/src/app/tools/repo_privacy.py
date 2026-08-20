"""Public-repository privacy check: refuse to track private artifact classes.

This repository is public (docs/privacy.md). Secret *content* is caught by
gitleaks in CI; this check catches the other half — whole files that should
never be tracked no matter what is inside them: environment files, OAuth
client downloads, key material, database dumps, exports, logs.

Deliberately dumb. It matches file names, not contents: no PII heuristics, no
entropy scoring, nothing that could produce false confidence. Architecture
(the ignore rules, the data boundary) is the real control; this is the tripwire
that tells you the architecture was bypassed.

    uv run python -m app.tools.repo_privacy --root ../..
    python apps/api/src/app/tools/repo_privacy.py            # stdlib only
"""

import argparse
import fnmatch
import subprocess
import sys
from pathlib import PurePosixPath

# Environment templates are the point of `.env.example` — allow them by name.
ENV_TEMPLATE_SUFFIXES = (".example", ".template", ".sample", ".dist")

# (glob, why it must not be tracked). Globs match the file NAME unless the
# pattern contains a slash, in which case they match the repo-relative path.
RULES: tuple[tuple[str, str], ...] = (
    (".env", "environment file — real configuration and secrets"),
    (".env.*", "environment file — real configuration and secrets"),
    ("*.pem", "private key / certificate material"),
    ("*.key", "private key material"),
    ("*.p12", "key store"),
    ("*.pfx", "key store"),
    ("id_rsa*", "SSH private key"),
    ("client_secret*.json", "Google OAuth client download"),
    ("credentials.json", "provider credential export"),
    ("service-account*.json", "cloud service-account key"),
    ("*token*.json", "OAuth/API token cache"),
    ("token.pickle", "OAuth token cache"),
    ("*.sqlite", "database file — runtime personal data"),
    ("*.sqlite3", "database file — runtime personal data"),
    ("*.db", "database file — runtime personal data"),
    ("*.dump", "database dump"),
    ("*.sql.gz", "compressed database dump"),
    ("*.bak", "backup file"),
    ("*.log", "log file — may contain personal context"),
    ("logs/**", "log directory — may contain personal context"),
    ("private/**", "private runtime directory (docs/privacy.md)"),
    ("exports/**", "data export directory"),
    ("backups/**", "backup directory"),
    (".claude/settings.local.json", "machine-local tool settings"),
)

# Migrations are the one legitimate home for SQL in this repository.
SQL_ALLOWED_PARENTS = ("migrations",)


def _matches(pattern: str, path: str) -> bool:
    if "/" in pattern:
        return fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(path, f"{pattern}/*")
    return fnmatch.fnmatch(PurePosixPath(path).name, pattern)


def dangerous_reason(path: str) -> str | None:
    """Why this repo-relative path must not be tracked, or None if it is fine."""
    name = PurePosixPath(path).name
    parts = PurePosixPath(path).parts

    if name.startswith(".env") and name.endswith(ENV_TEMPLATE_SUFFIXES):
        return None  # .env.example and friends are the documented templates

    if name.endswith(".sql"):
        return None if any(part in SQL_ALLOWED_PARENTS for part in parts) else "SQL dump"

    for pattern, reason in RULES:
        if _matches(pattern, path):
            return reason
    return None


def tracked_files(root: str) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.split("\0") if line]


def check(paths: list[str]) -> list[tuple[str, str]]:
    findings = [(path, reason) for path in paths if (reason := dangerous_reason(path))]
    return sorted(findings)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fail if private artifacts are tracked by git.")
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    args = parser.parse_args()

    findings = check(tracked_files(args.root))
    if not findings:
        print("repo privacy check: no private artifact classes tracked")
        return 0

    print("repo privacy check FAILED — these files must not be committed:", file=sys.stderr)
    for path, reason in findings:
        print(f"  {path}: {reason}", file=sys.stderr)
    print(
        "\nRemove them from the index (`git rm --cached <path>`), add the pattern to "
        ".gitignore, and rotate anything they exposed. See docs/privacy.md.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
