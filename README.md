# Life Dashboard OS

A personal operating system that answers one question: **"What should I focus on today?"**

Recommendations over dashboards — see [CLAUDE.md](CLAUDE.md) for principles,
[docs/architecture.md](docs/architecture.md) for the design,
[docs/mvp.md](docs/mvp.md) for scope, and [docs/epics.md](docs/epics.md) for the plan.

> **This repository is public; the data it operates on is not.** The repo holds
> the application, schemas, docs and *synthetic* demo data only. Credentials,
> OAuth tokens, calendar contents, tasks and logs live in the local runtime and
> are never committed. Read [docs/privacy.md](docs/privacy.md) before
> contributing, screenshotting, or writing a fixture.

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
pnpm local                  # compose up (postgres, redis, api, worker) + web dev server
pnpm seed                   # optional: synthetic demo data (fictional persona)
```

Then open `http://localhost:3000`. **Today** is the product surface; Calendar,
Tasks, Activity, Integrations and Settings hang off the sidebar. No accounts,
no sign-up, no `.env` file needed. The api container runs
`alembic upgrade head` before serving, so the schema is always current.

**Demo mode** — see the app populated, with no personal account anywhere:

```sh
pnpm seed                   # writes synthetic calendar + tasks (source='demo')
$env:DEMO_MODE='1'; pnpm dev    # PowerShell   (bash: DEMO_MODE=1 pnpm dev)
pnpm seed:clear             # removes the demo rows; real data untouched
```

Demo mode only changes presentation: it labels the runtime as demo and shows
example recommendation cards where the E5 agent will later put real ones. A
personal runtime never displays invented data.

**Local-first (E1):** this is a single-user app that lives on your machine.
`AUTH_MODE=local` (the default) means no login; the API and web ports bind to
`127.0.0.1` only, and local mode refuses to run with `ENV=production`. The
full Clerk auth flow (sign-in wall, owner-email allowlist, JWT verification)
is built, tested, and dormant — setting Clerk keys turns it on if the app
ever moves to the web ([docs/setup-deploy.md](docs/setup-deploy.md)).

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
uv run alembic upgrade head            # apply migrations (needs compose postgres)
uv run uvicorn app.main:app --reload   # api on :8000
uv run pytest               # tests (DB tests skip unless RUN_DB_TESTS=1)
uv run ruff check . ; uv run mypy      # lint + types
```

### Contracts (the Python ↔ TS bridge)

`packages/contracts` holds the OpenAPI spec exported from FastAPI and the TS
types generated from it — the only place the two languages meet. After any
API surface change:

```sh
pnpm contracts              # re-export openapi.json + regenerate TS types
```

Commit the result; CI fails on drift (generated files stale vs. the API).

### Database

Schema changes go through Alembic — never edit tables by hand:

```sh
cd apps/api
uv run alembic revision --autogenerate -m "describe change"   # then review it!
uv run alembic upgrade head
```

DB-backed tests (migration cycle, upsert idempotency) run when
`RUN_DB_TESTS=1` and a Postgres is reachable; CI provides one, locally use
the compose `postgres`. Fair warning: the migration test rebuilds the schema
from scratch — dev data is disposable (`pnpm seed` restores the demo data).

## Repository layout

```
apps/
  web/        Next.js app — the Jarvis shell (local mode; dormant Clerk auth)
    app/(dashboard)/  layout = shell; Today, Calendar, Tasks, Activity,
                      Integrations, Settings
    components/ ui/ (primitives), shell/ (sidebar, ⌘K command bar, context
                rail), recommendations/ (card + evidence), widgets/ (calendar,
                tasks — one folder per evidence widget)
    lib/      api.ts (typed contracts client), db.ts (read-only RSC reads),
              status.ts, time.ts, demo.ts + demo-data.ts (synthetic)
  api/        FastAPI app + worker (one Docker image, two entrypoints)
    src/app/  Python package: app.main, app.worker, app.seed, app.demo_data
              (synthetic dataset), app.core.* (config, db), app.modules.auth,
              app.modules.domain (models, event upserts), app.modules.ingest,
              app.tools.repo_privacy (public-repo tripwire)
    migrations/  Alembic migrations (schema v1: users, connected_accounts,
                 events, calendar_events, tasks, recommendations, agent_runs)
packages/
  contracts/  openapi.json (exported from FastAPI) + generated TS types —
              the ONLY bridge between the Python and TS worlds
infra/        Dockerfiles and deploy config (Railway config-as-code, dormant)
docs/         Architecture, MVP scope, epics, privacy boundary, setup guides
private/      (git-ignored, create on demand) private runtime scratch/exports
compose.yaml  Local full-stack: postgres+pgvector, redis, api (auto-migrates),
              worker, web*
```

\* `web` runs in compose only under `--profile full`.

> Note: the Python package lives at `apps/api/src/app/` (imported as `app.*`),
> a deliberate deviation from the bare `src/` sketch in the architecture doc —
> top-level modules named `core`/`modules` would be an import-collision hazard.

## Quality gates (run in CI on every push/PR)

- **web:** `eslint`, `tsc --noEmit`, `vitest`, `next build` (both auth modes)
- **api:** `ruff check`, `ruff format --check`, `mypy --strict`, `pytest`
  (incl. migration-cycle + upsert-idempotency tests against a pgvector
  service container)
- **contracts:** regenerate openapi.json + TS types; fail on drift
- **privacy:** gitleaks (pinned, full history, redacted output) + the
  tracked-artifact check (`pnpm privacy`) — see [docs/privacy.md](docs/privacy.md)

## Status

E2.5 done: the repository is hardened for public disclosure (privacy
invariants in CLAUDE.md + [docs/privacy.md](docs/privacy.md), artifact-class
ignores, CI secret scan, synthetic demo data, no personal values in logs or
UI chrome) and the walking skeleton is replaced by the permanent Jarvis shell
— sidebar, `⌘K` command bar, quick capture, context rail, and a Today page
built around the recommendation card with evidence and Accept/Done/Dismiss.

E3 (calendar connector) code-complete: OAuth connect flow with an AES-GCM
token vault, incremental sync via `syncToken` (410 → full resync, −14/+30
day backfill, transactional cursor), a 5-minute worker poll, the
`reauth_required` → reconnect-banner flow for Google's weekly testing-mode
token expiry, and the calendar widget. **One manual step remains:**
[docs/setup-google.md](docs/setup-google.md) (~15 min of Google Cloud
console clicks) — until then the widget shows a setup hint and everything
else works. Also done: E4 tasks (quick-add widget + owner-scoped CRUD),
E2 data foundation (Alembic schema v1, contracts drift check, RSC reads).
Local-first (`AUTH_MODE=local`), Clerk/deploy dormant
([docs/setup-deploy.md](docs/setup-deploy.md)). Next: E5 — the
recommendation agent. See [docs/epics.md](docs/epics.md).
