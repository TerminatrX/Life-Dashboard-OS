# Life Dashboard OS

A personal operating system that answers one question: **"What should I focus on today?"**

Recommendations over dashboards — see [CLAUDE.md](CLAUDE.md) for principles,
[docs/architecture.md](docs/architecture.md) for the design,
[docs/mvp.md](docs/mvp.md) for scope, and [docs/epics.md](docs/epics.md) for the plan.

## Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js (App Router), TypeScript, Tailwind v4, shadcn/ui |
| Backend | FastAPI (Python 3.12+), managed with [uv](https://docs.astral.sh/uv/) |
| Database | PostgreSQL 16 + pgvector |
| Cache/Jobs | Redis (arq) |
| Agents | LangGraph (E5) |
| Local dev | Docker Compose |

## Prerequisites

- Node ≥ 22 and [pnpm](https://pnpm.io/) 10 (`npm install -g pnpm@10`)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Docker Desktop

## Quickstart

```sh
pnpm install                # JS workspace deps
docker compose up -d        # postgres, redis, api, worker
pnpm dev                    # Next.js dev server → http://localhost:3000
```

The dashboard at `http://localhost:3000` shows the live API status — if it says
`ok`, the whole skeleton is wired.

**Configuration:** defaults work out of the box; no `.env` needed. To override,
each app loads its own file (a repo-root `.env` is read by *neither* app):

- `apps/api/.env` — FastAPI/worker settings (see `.env.example` for variables)
- `apps/web/.env.local` — Next.js (e.g. `API_URL`)

**Fully dockerized web** (slower on Windows; the native `pnpm dev` flow above is
recommended): `docker compose --profile full up`

### Working on the API natively

```sh
cd apps/api
uv sync                     # creates .venv with dev tools
uv run uvicorn app.main:app --reload   # api on :8000
uv run pytest               # tests
uv run ruff check . ; uv run mypy      # lint + types
```

## Repository layout

```
apps/
  web/        Next.js app — dashboard UI
  api/        FastAPI app + worker (one Docker image, two entrypoints)
    src/app/  Python package ("app.main", "app.worker", "app.core.*")
packages/     Cross-language contracts (OpenAPI → TS client, lands in E2)
infra/        Dockerfiles and deploy config
docs/         Architecture, MVP scope, epics
compose.yaml  Local full-stack: postgres+pgvector, redis, api, worker, web*
```

\* `web` runs in compose only under `--profile full`.

> Note: the Python package lives at `apps/api/src/app/` (imported as `app.*`),
> a deliberate deviation from the bare `src/` sketch in the architecture doc —
> top-level modules named `core`/`modules` would be an import-collision hazard.

## Quality gates (run in CI on every push/PR)

- **web:** `eslint`, `tsc --noEmit`, `vitest`, `next build`
- **api:** `ruff check`, `ruff format --check`, `mypy --strict`, `pytest`

## Status

E0 (walking skeleton) complete. Next: E1 — Clerk auth + Vercel/Railway deploy.
See [docs/epics.md](docs/epics.md) for the full sequence.
