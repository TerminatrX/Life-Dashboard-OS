# syntax=docker/dockerfile:1
# Single image for both the api and worker services (compose overrides the command).
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.20 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /srv/api

# Dependency layer first so code changes don't bust the cache.
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY apps/api/src ./src
COPY apps/api/alembic.ini ./alembic.ini
COPY apps/api/migrations ./migrations
RUN uv sync --frozen --no-dev

# Run as non-root: this image will eventually handle OAuth tokens (E3+).
RUN groupadd -r app && useradd -r -g app -d /srv/api app
USER app

ENV PATH="/srv/api/.venv/bin:$PATH"
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
