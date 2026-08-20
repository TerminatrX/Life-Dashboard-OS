# MVP Implementation Epics

> Status: approved plan · Last updated: 2026-08-19
>
> Derived from [mvp.md](mvp.md) and [architecture.md](architecture.md). Seven epics
> plus one interstitial (E2.5), vertically sliced where possible (each ships
> something visible).
>
> Execution order: **E0 → E1 → E2 → E2.5 → E3 ∥ E4 → E5 → E6**. E4 has no dependency
> on E3, so it is the slack work whenever calendar/OAuth plumbing stalls — which it
> will. E2.5 was inserted after the repository went public: it is a foundation epic
> (privacy boundary + experience shell), not a feature, and it does not change what
> E3–E6 deliver.

```
E0 repo ──► E1 auth+deploy ──► E2 data ──► E2.5 privacy+shell ──┬──► E3 calendar ──┬──► E5 agent ──► E6 hardening
                                                                └──► E4 tasks ─────┘
```

---

## E0 — Repo scaffolding & local dev environment

**Objective:** A monorepo where a fresh clone reaches a running full stack with two
commands, and CI enforces quality from commit one.

**Dependencies:** None.

**Deliverables:**
- pnpm workspace; `apps/web` (Next.js App Router, TS strict, Tailwind, shadcn/ui init)
- `apps/api` (FastAPI skeleton, `uv`, ruff, mypy strict, pytest; `/healthz`)
- `compose.yaml` (web, api, worker, postgres+pgvector, redis) +
  `infra/docker/api.Dockerfile` (one image, two entrypoints)
- GitHub Actions CI: lint + typecheck + test for both apps; `.env.example`

**Files likely affected:** `pnpm-workspace.yaml`, `compose.yaml`, `apps/web/*`,
`apps/api/{pyproject.toml, src/main.py, src/core/config.py}`,
`infra/docker/api.Dockerfile`, `.github/workflows/ci.yml`, `.env.example`

**Testing requirements:** One trivial test per app proving the harnesses run; compose
healthchecks on postgres/redis/api (the worker is observable via heartbeat logs — it
exposes no port to probe).

**Definition of done:** Fresh clone → `pnpm install && docker compose up` →
`/healthz` 200, worker logs heartbeat; web on :3000 via native `pnpm dev` (the
recommended path on Windows) or `docker compose --profile full up`; CI green on a PR.

---

## E1 — Auth + deployed walking skeleton

> **Scope change (2026-07-04, owner decision):** the app is local-first for
> now — it lives on the owner's machine, not the web. E1 shipped with
> `AUTH_MODE=local` as the default (no login; loopback-only ports are the
> perimeter; the mode is refused when `ENV=production`). The Clerk allowlist
> auth and Vercel/Railway configs below are built and tested but **dormant**;
> docs/setup-deploy.md activates them if a web deployment returns. Later
> epics' "on the deployed system" acceptance language reads "on the local
> stack" until then.

**Objective:** A live URL only the owner can log into, with the deploy pipeline every
later epic rides on.

**Dependencies:** E0.

**Deliverables:**
- Clerk in Next.js: middleware, sign-in page, **owner-email allowlist**
- FastAPI auth dependencies: Clerk JWT verification via JWKS (`user`-scoped) +
  shared-secret header (`system`-scoped, for worker)
- Vercel project (web) + Railway services (api, worker, pg, redis); secrets
  configured; auto-deploy from `main`

**Files likely affected:** `apps/web/middleware.ts`, `apps/web/app/(auth)/*`,
`apps/web/app/(dashboard)/page.tsx`, `apps/api/src/modules/auth/{clerk.py, deps.py}`,
`vercel.json`, `infra/railway.toml`

**Testing requirements:** Integration tests with mocked JWKS: no token → 401, valid
token + non-allowlisted email → 403, system endpoints reject missing/wrong secret.
Manual: log in on the deployed URL.

**Definition of done:** Acceptance criterion 8 (only the owner's email authenticates;
unauthenticated → 401) passes **on the deployed system**; merge to `main` auto-deploys
both apps.

---

## E2 — Data foundation & contracts

**Objective:** Schema v1 under migration control, and the typed bridge between Python
and TS so neither side ever hand-writes the other's types.

**Dependencies:** E0 (deploy-time migration step hooks into E1's pipeline).

**Deliverables:**
- Alembic setup + initial migration: `users`, `connected_accounts`, `events` (with the
  `UNIQUE(user_id, source, source_id)` constraint), `calendar_events`, `tasks`,
  `recommendations`, `agent_runs`; pgvector extension enabled (column nullable, unused)
- SQLAlchemy models per domain module; `core/db.py`
- `packages/contracts`: FastAPI OpenAPI export → TS client codegen, wired into CI as a
  **drift check**
- Read-only Postgres client for web RSC

**Files likely affected:** `apps/api/migrations/*`,
`apps/api/src/modules/domain/models.py`, `apps/api/src/core/db.py`,
`packages/contracts/*`, `apps/web/lib/{api.ts, db.ts}`, CI workflow

**Testing requirements:** Migration up→down→up against ephemeral PG in CI; upsert
idempotency test (same `(user_id, source, source_id)` twice → one row); CI fails if the
generated TS client is stale.

**Definition of done:** Migrations run automatically on deploy; contract drift breaks
CI; a dummy seeded event renders through the RSC read path.

---

## E2.5 — Public-repo privacy hardening & Jarvis experience shell

**Objective:** Make the public repository permanently safe to publish, and replace the
walking-skeleton page with the application shell every later epic ships into. No new
domain functionality.

**Dependencies:** E2. **Inserted:** 2026-08-19, after the repository was made public —
the privacy boundary is cheapest to establish before connectors start writing personal
data into the database, and the shell is cheapest to establish before E5 designs a page
inside it.

**Deliverables:**
- Privacy invariants in `CLAUDE.md` (public-repo, data boundary, synthetic-data,
  logging, AI/agent, screenshot) + `docs/privacy.md` as the contributor-facing rules
- Hardened `.gitignore`/`.dockerignore` artifact classes; documented `private/` runtime
  directory; footgun fixes (seed no longer logs the owner email, the UI no longer
  renders the account email)
- CI `privacy` job: gitleaks (pinned, full history, redacted) + a tracked-artifact
  check (`app.tools.repo_privacy`)
- Synthetic demo dataset (`app.demo_data`, persona *Alex Example*) written by
  `pnpm seed` / removed by `pnpm seed:clear`; `DEMO_MODE=1` presentation flag
- Permanent shell: sidebar (Primary/Plan/Life/System, planned domains labelled, not
  faked), top bar with `Ask Jarvis anything…` (⌘K) and quick capture, right context
  rail, dark-first design tokens + shadcn-shaped UI primitives
- Today page: priorities → schedule → tasks, with the recommendation card primitive
  (action, rationale, priority, estimate, related goal/project, evidence,
  "Why am I seeing this?", Accept/Done/Dismiss)

**Files likely affected:** `CLAUDE.md`, `docs/privacy.md`, `.gitignore`,
`.dockerignore`, `.gitleaks.toml`, `.github/workflows/ci.yml`,
`apps/api/src/app/{demo_data.py, seed.py, tools/repo_privacy.py}`,
`apps/web/app/(dashboard)/*`, `apps/web/components/{ui,shell,recommendations}/*`,
`apps/web/lib/{demo.ts, demo-data.ts, status.ts, time.ts}`

**Testing requirements:** synthetic-data invariants (no non-reserved addresses, no
phone-shaped strings, evidence on every demo recommendation); seed emits no email in
logs (DB-gated); tracked-artifact matcher unit tests + the real index; nav honesty
(planned items have no route); command bar opens/filters/escapes and refuses to fake an
answer; recommendation card evidence disclosure and Accept/Done/Dismiss.

**Definition of done:** gitleaks and the artifact check pass in CI; a fresh clone with
`pnpm seed` + `DEMO_MODE=1` shows a polished app containing only synthetic data; no
surface renders the owner's email; all pre-existing quality gates still pass.

**Explicitly not in E2.5:** no LLM behind the command bar, no recommendation
persistence, no new domains, no git-history rewrite.

---

## E3 — Calendar connector, reconnect flow, calendar widget

**Objective:** The database mirrors Google Calendar within 5 minutes and survives the
weekly testing-mode token death. The riskiest plumbing in the MVP.

**Dependencies:** E1 (deployed callback URL, auth), E2 (schema).

**Deliverables:**
- Google Cloud project + consent screen (manual steps captured in
  `docs/setup-google.md`)
- Connect flow: authorize URL → callback → AES-GCM token vault
- `Connector` interface + `GoogleCalendarConnector`: incremental sync via `syncToken`,
  410-Gone full resync, backfill (−14/+30 days)
- Worker: APScheduler 5-minute poll; cursor advanced transactionally with writes
- `reauth_required` state + reconnect banner; stale-data warning
- Calendar evidence widget (today/upcoming list)

**Files likely affected:**
`apps/api/src/modules/ingest/{base.py, google_calendar.py, sync.py}`,
`apps/api/src/modules/auth/token_vault.py`, `apps/api/src/worker.py`,
`apps/web/components/widgets/calendar/*`, `apps/web/app/(dashboard)/connect/*`,
`docs/setup-google.md`

**Testing requirements:** Unit tests on recorded API fixtures: normalize mapping,
cursor advance, 410 → full resync, recurring-event edge cases. Idempotency: replay the
same payload → zero new rows. Token refresh failure → `reauth_required`, sync paused,
no crash loop. Manual E2E on the deployed system: create/move/delete in Google →
reflected ≤5 min; revoke access → banner → reconnect → sync resumes.

**Definition of done:** Acceptance criteria 2 and 3 pass on the deployed system.

---

## E4 — Manual tasks

**Objective:** Task capture in ≤10 seconds, giving the agent its second signal source.
Deliberately boring; parallelize with E3.

**Dependencies:** E1, E2. **Not** E3.

**Deliverables:** Tasks CRUD endpoints (owner-scoped); quick-add component (title,
due, priority); task list widget with done toggle; contracts regenerated.

**Files likely affected:** `apps/api/src/modules/domain/tasks.py`, API router,
`apps/web/components/widgets/tasks/*`, `packages/contracts`

**Testing requirements:** API CRUD + authz tests (session user ≠ row `user_id` →
403/404); one component test for quick-add. Don't gold-plate.

**Definition of done:** Flow 3 works on the deployed system; tasks persist, render,
and toggle.

---

## E5 — Recommendation agent

**Objective:** The product: every morning at 7am (and on Regenerate), 3–5 ranked
recommendations with rationale and evidence, with Accept/Done/Dismiss feeding the next
run.

**Dependencies:** E3 and E4 (both data sources live).

**Deliverables:**
- 3-node LangGraph graph (`gather_candidates` → `reason` → `persist`), no checkpointer
- Candidate generators (SQL): conflicts, overdue/due-today tasks, free gaps, dismiss
  history — one module per domain under `agents/domains/`
- `save_recommendation` with **code-level evidence validation**: reject empty or
  dangling evidence IDs
- 7am cron (worker) + Regenerate endpoint (arq job, status polled by UI)
- Recommendation card UI: action, rationale, evidence links resolving to widgets,
  Accept/Done/Dismiss
- Token budgets: per-run and per-day hard-stop, usage recorded in `agent_runs`;
  LangSmith tracing
- Eval suite: fixture DB + ~8 scripted scenarios

**Files likely affected:**
`apps/api/src/modules/agents/{graphs/focus.py, domains/calendar.py, domains/tasks.py, prompts/*, evals/*}`,
`apps/api/src/modules/domain/recommendations.py`, `apps/api/src/worker.py`,
`apps/web/components/recommendations/*`, `apps/web/app/(dashboard)/page.tsx`

**Testing requirements:** Unit: each candidate generator against fixtures; evidence
validation rejects fabricated IDs; budget hard-stop aborts a run mid-flight. Evals:
structural checks (count, schema, evidence present) run on every PR with a mocked
model; the ~8 behavioral scenarios ("flags the 9am conflict," "surfaces overdue P1,"
"respects dismiss history") run against the **real model** nightly + on demand —
live-LLM evals on every PR are slow, flaky, and expensive.

**Definition of done:** Acceptance criteria 1, 4, 6, 7 pass; the owner wakes up to a
useful card.

---

## E6 — Hardening & ops

**Objective:** Boring reliability — instrument, audit, and rehearse failure on the
system that now exists.

**Dependencies:** E5.

**Deliverables:** Sentry (both apps) with scrubbing; OTel auto-instrumentation
exporting via OTLP; structured-logging audit (IDs, never bodies/tokens); backfill CLI
command; **performed** backup-restore drill; Dependabot; verification that no
external-write code path exists (criterion 5); `docs/runbook.md` (reconnect, resync,
restore, budget-alert procedures)

**Files likely affected:** `apps/api/src/core/telemetry.py`, web Sentry config,
`.github/dependabot.yml`, `docs/runbook.md`

**Testing requirements:** Restore drill executed against a scratch instance and
documented; log-output audit for PII; grep/audit of the connector surface confirming
read-only.

**Definition of done:** Acceptance criteria 5 and 9 pass; the runbook covers the four
failure modes that will actually occur.

---

## Scheduling notes

0. **E2.5 is a one-time foundation cost** (2026-08-19). It buys the privacy boundary a
   public repository needs and the UI shell E3–E5 render into; it adds no domain
   functionality and no schema. Everything below is unchanged by it.
1. **E3 is the schedule risk** (OAuth + sync semantics + deployed-callback iteration);
   E4 exists as parallel slack.
2. **E5's eval split** (structural-on-PR, behavioral-nightly) keeps CI fast without
   flying blind on prompt changes.
