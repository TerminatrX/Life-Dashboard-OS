# Life Dashboard OS — Architecture

> Status: approved design, pre-implementation · Last updated: 2026-06-11
>
> This document records how the principles in [CLAUDE.md](../CLAUDE.md) are realized,
> including two interpretation decisions (§7, §6) made explicitly rather than implicitly.

## 0. Design assumptions

| # | Assumption | Notes |
|---|---|---|
| A1 | Single user, personal tool; clean path to ~10 users (family), no multi-tenant SaaS tax now | `user_id` on every table anyway — retrofitting tenancy is brutal |
| A2 | Product = **recommendation engine** answering "What should I focus on today and this week?" Widgets are evidence panels, not the product | Per CLAUDE.md core principle |
| A3 | "Production-grade" means: no silent data loss, encrypted credentials, observable failures, restorable backups — **not** Kubernetes, microservices, or multi-region | |
| A4 | Web-first; mobile = responsive web | |
| A5 | Two languages (TS frontend, Python backend) bridged only by a generated OpenAPI contract | See risk table §11 |

## 1. High-level architecture

Three deployables: web, api, worker (api and worker share one Docker image).

```
                        ┌────────────────────────────────────────────┐
                        │                  Browser                   │
                        └───────────────────┬────────────────────────┘
                                            │ HTTPS (Clerk session)
                        ┌───────────────────▼────────────────────────┐
                        │   apps/web — Next.js (Vercel)              │
                        │   • Recommendations page (the product)     │
                        │   • Evidence widgets (calendar, inbox, …)  │
                        │   • RSC reads DB directly for display;     │
                        │     mutations + agent calls → API          │
                        └──────┬──────────────────────┬──────────────┘
                               │ SQL (read)           │ REST/SSE (Clerk JWT)
                ┌──────────────▼───────┐   ┌──────────▼──────────────────────┐
                │  Postgres + pgvector │◄──┤  apps/api — FastAPI             │
                │  • events (unified)  │   │  MODULAR MONOLITH:              │
                │  • recommendations   │   │  • ingest   (connectors, sync)  │
                │  • domain tables     │   │  • agents   (LangGraph)         │
                │  • agent checkpoints │   │  • actions  (HITL approval)     │
                └──────────────────────┘   │  • auth     (token vault)       │
                ┌──────────────────────┐   │  • domain   (pure logic)        │
                │  Redis               │◄──┴──────────┬──────────┬───────────┘
                │  • Streams: internal │              │          │
                │    event bus         │   ┌──────────▼───┐  ┌───▼──────────┐
                │  • arq job queue     │   │ Google APIs  │  │ Anthropic    │
                │  • hot-read cache    │   │ Gmail / Cal  │  │ API (Claude) │
                └──────────▲───────────┘   │ (poll @ edge)│  └──────────────┘
                           │               └──────────────┘
                ┌──────────┴──────────────────────────────────────────┐
                │  worker — same image, worker entrypoint             │
                │  • cron: poll connectors w/ sync tokens             │
                │  • Stream consumers: normalize → persist → embed    │
                │  • arq jobs: agent runs, action execution           │
                └─────────────────────────────────────────────────────┘
```

Key calls:

- **Modular monolith, not microservices.** Boundaries are Python modules with enforced
  import rules (§3), not network hops.
- **Event-driven internally** (Redis Streams), **polled at the Google edge** for MVP.
  Interpretation decision recorded in §7.
- **Postgres holds all durable state** (domain data, vectors, agent checkpoints).
  **Redis holds flow** (event bus, job queue, cache). Redis is rebuildable; Postgres is
  the thing you back up.

## 2. Monorepo folder structure

pnpm workspaces + `uv` for Python. Turborepo only if/when build times hurt.

```
life-dashboard-os/
├── apps/
│   ├── web/                      # Next.js (App Router)
│   │   ├── app/
│   │   │   ├── (dashboard)/      # recommendations page + evidence drill-downs
│   │   │   ├── (auth)/           # Clerk routes
│   │   │   └── api/              # Clerk webhooks only — business logic lives in apps/api
│   │   ├── components/
│   │   │   ├── recommendations/  # the product surface: rec cards, accept/dismiss, evidence links
│   │   │   ├── widgets/          # one folder per evidence widget (calendar, inbox, habits…)
│   │   │   └── ui/               # shadcn/ui primitives
│   │   └── lib/                  # generated API client, read-only db client
│   │
│   └── api/                      # FastAPI + worker (one image)
│       ├── src/
│       │   ├── modules/
│       │   │   ├── ingest/       # connectors/, sync.py, normalize.py, stream producers
│       │   │   ├── agents/
│       │   │   │   ├── graphs/   # orchestrating graph(s)
│       │   │   │   ├── domains/  # per-domain modules: tools + prompts + candidate generators
│       │   │   │   └── evals/    # fixture DB + scripted scenarios (CI)
│       │   │   ├── actions/      # proposed-action queue, approval state machine, executors
│       │   │   ├── domain/       # events, tasks, habits, recommendations — pure logic
│       │   │   └── auth/         # Google token vault, Clerk JWT validation
│       │   ├── core/             # db, redis, config, telemetry (OTel), streams
│       │   ├── main.py           # API entrypoint
│       │   └── worker.py         # worker entrypoint (cron + consumers + arq)
│       ├── migrations/           # Alembic
│       └── tests/
│
├── packages/
│   └── contracts/                # OpenAPI spec + generated TS types — the ONLY bridge
│                                 # between the Python and TS worlds
├── infra/
│   └── docker/                   # api Dockerfile
├── docs/
│   └── architecture.md           # this document
├── compose.yaml                  # web, api, worker, postgres, redis — full local parity
├── CLAUDE.md
└── pnpm-workspace.yaml
```

Contract rule: **`packages/contracts` is the single source of truth for the API
surface.** FastAPI emits OpenAPI → codegen TS client → web never hand-writes a fetch
type. This is what keeps the two-language tax payable.

## 3. Backend service boundaries (logical, not physical)

| Module | Owns | May import | Never |
|---|---|---|---|
| `ingest` | OAuth'd connectors, sync cursors, raw→normalized mapping, stream production | `domain`, `core` | `agents` |
| `domain` | Unified event model, tasks, habits, recommendations — pure business logic | `core` only | anything I/O-bound except the DB |
| `agents` | LangGraph graphs, domain agent-modules, run lifecycle | `domain`, `actions` | `ingest` internals (reads via `domain`) |
| `actions` | Proposed-action queue, approval state machine, executors | `domain`, connector *write* clients | — |
| `auth` | Token vault (encrypted Google tokens), Clerk JWT checks | `core` | — |

Two rules that matter more than the table:

1. **Agents read the database, never live APIs.** Ingestion makes the DB a complete
   mirror; the agent reasons over it. Runs stay fast, cheap, replayable, and testable
   with fixtures.
2. **Agents never execute writes directly** — they emit *proposed actions* into
   `actions`, which holds them for human approval (§6). This is the CLAUDE.md
   "human approval before external actions" invariant, made structural.

Split a module into a real service only when it shows a different scaling profile or
failure domain *in practice*. First plausible candidate: `ingest` (bursty,
third-party-flaky). Not expected at single-user scale.

## 4. Frontend architecture

- **Next.js App Router.** Display pages are Server Components reading Postgres directly
  (read-only client). Mutations and agent interactions go through the generated FastAPI
  client.
- **Recommendations-first layout:** the recommendations card is the page, not a widget
  among widgets. Each recommendation shows action + rationale + evidence links;
  accept/dismiss/done controls write back `status` (the feedback signal, §5).
  Evidence widgets (calendar, inbox triage, habits) are drill-downs answering "why?".
- **Widget model:** each evidence widget is a self-contained folder — server data
  loader + client component + skeleton. Adding a life-domain = widget folder + domain
  module + agent domain-module. That is the "OS" extensibility story; no plugin system.
- **State:** RSC + TanStack Query for interactive bits. No global client store until a
  real cross-widget need appears.
- **Agent UX:** SSE (not WebSockets) for streaming agent output; inline approve/reject
  cards for proposed actions.
- **UI kit:** shadcn/ui + Tailwind.
- **Auth:** Clerk components for sign-in; middleware allowlists the owner's email.

## 5. Database schema (design sketch)

Postgres 16 + pgvector. Load-bearing idea: **one unified `events` stream for
cross-domain reasoning, plus thin domain tables for type-specific fields.**

```
users               id, clerk_user_id, email, created_at
connected_accounts  id, user_id, provider, scopes[],
                    access_token_enc, refresh_token_enc,   -- AES-GCM, key in env only
                    sync_cursor jsonb,                     -- Gmail historyId, Cal syncToken
                    status, last_synced_at

events              id, user_id, source(gmail|gcal|manual|...),
                    source_id, kind(email|meeting|task|habit_log|metric),
                    occurred_at, title, body_text, metadata jsonb,
                    embedding vector(1024) NULL,           -- lazy, on first semantic need
                    UNIQUE(user_id, source, source_id)     -- idempotent upserts

emails              event_id PK→events, thread_id, from_addr, to_addrs[],
                    labels[], is_unread, snippet
calendar_events     event_id PK→events, starts_at, ends_at, attendees jsonb,
                    location, recurrence_id
tasks               id, user_id, title, status, due_at, source, priority
habits              id, user_id, name, schedule jsonb
habit_logs          id, habit_id, logged_at, value
metrics             id, user_id, kind(weight|sleep|spend|...), value, unit, at

recommendations     id, user_id, agent_run_id, horizon(today|week),
                    action_md, rationale_md, priority_score,
                    evidence jsonb,                        -- event/task/metric ids cited
                    status(proposed|accepted|done|dismissed|expired),
                    resolved_at, created_at

proposed_actions    id, agent_run_id, kind(send_email|create_event|...),
                    payload jsonb, status(proposed|approved|rejected|executed|failed),
                    approved_at, executed_at, result jsonb

agent_runs          id, user_id, graph_name, trigger(cron|user|event),
                    status, started_at, finished_at, error,
                    input jsonb, token_usage jsonb         -- cost budget enforcement
-- LangGraph PostgresSaver manages its own checkpoint tables
```

Deliberate choices:

- `UNIQUE(user_id, source, source_id)` makes every sync **idempotent** — re-polls and
  backfills are upserts, never dupes. This one constraint does more for
  "production-grade" than any infra choice.
- `recommendations.evidence` cites the rows behind every recommendation — the
  CLAUDE.md explainability invariant, enforced at the schema level.
- `recommendations.status` transitions are the **feedback loop**: accept/dismiss
  history feeds back into agent context ("user dismissed 3 similar suggestions this
  month") long before any ML.
- **pgvector, not a vector DB product** — corpus is thousands of rows, not millions.
- Job queue lives in **Redis (arq)**, not Postgres — per CLAUDE.md stack. Redis is
  treated as rebuildable flow-state; anything that must survive a flush is in Postgres.

## 6. LangGraph agent architecture

**Interpretation decision — "prefer modular agents over monoliths":** realized as
*modularity in code structure now, multi-agent topology later*. Each life-domain is a
self-contained module under `modules/agents/domains/` (tools + prompts + candidate
generators), composed into **one orchestrating graph**. Domains are added, tested, and
removed independently — modular by the definition that matters — without
supervisor-swarm token costs and compounding error rates at MVP scale. When a domain
genuinely outgrows the shared context window, its module promotes to a
**subgraph-invoked-as-tool** with no restructuring.

```
                ┌─────────────────────────────────────────────┐
   triggers ──► │         focus-recommendation graph          │
 • cron 7am     │                                             │
   (today)      │  gather_candidates (deterministic, SQL):    │
 • cron Sun     │    each domain module contributes candidate │
   (week)       │    facts — conflicts, overdue tasks,        │
 • user chat    │    breaking streaks, unanswered threads,    │
                │    accept/dismiss history                   │
                │                 ▼                           │
                │  reason (Claude + tools, looped):           │
                │    rank candidates against priorities,      │
                │    emit top-N recommendations with          │
                │    rationale + evidence ids                 │
                │    tools: search_events, get_thread,        │
                │      get_schedule, query_metrics,           │
                │      propose_action, save_recommendation    │
                │                 ▼                           │
                │  needs_approval? ──yes──► interrupt()       │ ◄─ resumes on
                │       │ no                                  │    approve/reject
                │       ▼                                     │    in UI
                │  persist recommendations / respond (SSE)    │
                └─────────────────────────────────────────────┘
        checkpoints: PostgresSaver (same DB)
```

- **`gather_candidates` is deterministic code, not LLM tool-calls.** The daily run must
  not burn tool round-trips rediscovering what SQL already knows. LLM tools are for
  *follow-up* exploration.
- **`interrupt()` + Postgres checkpointer is the human-in-the-loop spine:** any
  side-effecting `propose_action` pauses the graph; the run resumes on approval in the
  UI — even days later.
- **Two horizons, one graph:** `today` (daily cron) and `week` (Sunday cron) are the
  same graph with different candidate windows and prompt framing.
- **Evals before cleverness:** fixture DB + ~20 scripted scenarios in CI
  ("recommends resolving the 9am conflict", "never proposes sending without
  approval", "cites evidence for every recommendation"). Agent regressions are silent;
  this is the only net that catches them.

## 7. Event ingestion design

**Interpretation decision — "event-driven ingestion":** the principle is satisfied at
the **internal boundary**. Connectors (polling at the Google edge for MVP) emit
normalized events onto **Redis Streams**; everything downstream — normalize → persist →
embed → trigger-agent — is an independent stream consumer. The architecture *is*
event-driven; only the outermost Google edge is polled, because Google does not push
without Gmail `watch` → Cloud Pub/Sub (a webhook endpoint plus a 7-day watch-renewal
cron — real setup cost, near-zero MVP value for a daily-cadence product). Pub/Sub push
later replaces *just the edge*: the webhook handler produces onto the same stream, and
nothing downstream changes.

```
cron (worker, every 5 min)
  └► for each connected_account:
       1. incremental fetch using sync_cursor
          (Gmail users.history w/ historyId; Calendar events.list w/ syncToken)
       2. produce raw items onto Redis Stream  ingest:{provider}
       3. advance sync_cursor only after produced batch is acknowledged
       4. on 410 Gone / invalid cursor → full resync (safe: downstream upserts
          are idempotent on (user_id, source, source_id))

stream consumers (worker)
  normalize → UPSERT events + domain tables
            → enqueue arq jobs: embed (lazy), detect-significant (post-MVP)
```

- **Idempotency lives in the database constraint**, so at-least-once delivery from the
  stream is safe everywhere.
- **Connector interface** (`fetch_incremental(cursor)`, `normalize(raw)`,
  `execute_action(action)`) keeps Gmail/Calendar as implementations; Plaid, Strava,
  manual entry slot in later.

## 8. Authentication strategy

Two separate concerns — never conflated:

**(a) Who can open the dashboard → Clerk.** Clerk components in Next.js; FastAPI
verifies the Clerk session JWT (JWKS) on every user-scoped request. Owner-email
allowlist in middleware — this is a single-user system regardless of what Clerk would
happily allow. API endpoints are split `user`-scoped (Clerk JWT) vs `system`-scoped
(worker, shared-secret header) from day one.

**(b) The app's access to Google data → our token vault.** Own Google Cloud project;
OAuth tokens in `connected_accounts`, AES-GCM encrypted at rest with a key that exists
only in the API/worker environment — never in the web app, never in the DB, never in
logs. Refresh handled server-side by `ingest`.

Operational reality to design for now, not discover in week two: **Gmail readonly is a
Google "restricted" scope.** An unverified personal app runs in *testing* mode, where
**refresh tokens expire every 7 days**. Mitigation: build the "reconnect Google"
banner + re-auth flow before the second widget; treat `connected_accounts.status =
'reauth_required'` as a first-class state.

## 9. Deployment strategy

| Piece | Where | Why |
|---|---|---|
| Local dev | **Docker Compose** (web, api, worker, postgres, redis) | Full-stack parity, per CLAUDE.md |
| `apps/web` | **Vercel** | Zero-config Next.js, preview deploys |
| `apps/api` + worker | **Railway** (or Fly.io) — one image, two services | Always-on processes; agent runs and sync loops don't fit serverless timeouts |
| Postgres | **Neon** or Railway PG | Managed, PITR backups, pgvector |
| Redis | Railway Redis or Upstash | Flow-state only; rebuildable |
| Secrets | Platform env vars | Vault product is overkill at this scale |
| CI/CD | GitHub Actions | lint + typecheck + tests + **agent evals** → auto-deploy `main`; Alembic migrations on release |
| Observability | **OpenTelemetry** (FastAPI/worker auto-instrumented) + **LangSmith** for agent traces (via OTLP) + Sentry for errors | Per CLAUDE.md; LangSmith answers "why did it recommend that" |

Explicitly rejected: Kubernetes, Terraform, multi-region, blue-green. Infra cost
~$10–25/month; the dominant cost is the Claude API — capped by per-run and per-day
token budgets enforced in code and recorded in `agent_runs.token_usage`.

## 10. Security considerations (priority-ordered for this system)

0. **The repository is public; the runtime is private** (added E2.5). Source,
   schema, docs and synthetic demo data are committed; credentials, tokens and
   all personal content stay in the machine's environment. This is an
   architectural boundary with its own enforcement (ignore classes, CI secret
   scanning, synthetic-data tests, logging rules) — see
   [privacy.md](privacy.md). It constrains every item below: a mitigation that
   would put personal data in git is not a mitigation.
1. **Prompt injection is the #1 threat.** The agent reads email; email is
   attacker-controlled input sitting directly in the context window. Layered defenses:
   (a) the **approval gate on every side-effecting action is the hard backstop —
   no auto-approve mode, ever, for actions that exfiltrate data** (send/forward/share);
   (b) ingested content is wrapped in clearly delimited untrusted-content blocks in
   prompts; (c) `propose_action` validates recipients/targets against known contacts
   and flags anomalies.
2. **OAuth token vault** (§8b): encrypted at rest, key outside the DB, never logged,
   never sent to the browser. A leaked DB dump must not equal a Gmail breach.
3. **Least-privilege scopes:** start `gmail.readonly` + `calendar.readonly`. Add
   `gmail.send` only when the approval flow exists, and only via the executor path.
4. **Single-user lockdown:** owner allowlist at Clerk middleware; API denies any
   request whose session user ≠ row `user_id`.
5. **Data-at-rest blast radius:** this system is a cloud copy of an inbox. Managed PG
   encrypts at rest (verify backups inherit it); consider storing snippet +
   fetch-on-demand instead of full `body_text`.
6. **LLM data flow:** email content goes to the Anthropic API — a conscious,
   acceptable choice for personal use; keep a redaction hook in the prompt-assembly
   path for later tightening.
7. **Logging hygiene:** structured logs carry event *IDs*, never bodies or tokens.
   Sentry scrubbers on. OTel span attributes follow the same rule.
8. **Supply chain:** Dependabot on both ecosystems; agent/ingest stacks move fast.

## 11. Risks and tradeoffs

| Risk | Severity | Mitigation / honest take |
|---|---|---|
| Two-language monorepo doubles toolchains, CI, mental context | Medium, chronic | Contained by the OpenAPI contracts package. The all-TS alternative (LangGraph.js) remains viable if the tax proves too high — the architecture shape survives a language swap. |
| Google testing-mode 7-day token expiry | High — *will* happen | §8: reconnect flow is an MVP-phase feature, not a patch. |
| Redis as a second stateful service (vs the simpler pg-only design) | Low–Medium | Accepted per CLAUDE.md stack. Discipline: Redis holds only rebuildable flow-state; durable truth stays in Postgres. |
| LangGraph lock-in / API churn | Low–Medium | Graphs stay thin; prompts, tools, domain logic live outside graph definitions. The checkpoint/interrupt machinery is what's being bought — genuinely hard to hand-roll. |
| Agent quality unmeasurable without evals | High | Fixture-DB eval suite (§6) is non-negotiable; it is also the regression net for every prompt change. |
| LLM cost creep (cron agents = unbounded spend) | Medium | Per-run/per-day token budgets in code; recorded in `agent_runs`; alert at threshold. |
| Scope creep — "OS" framing invites platform-building | **The** project-killing risk | Widget + connector + domain-module pattern *is* the extensibility story. No plugin systems, generic schemas, or config DSLs. |
| Prompt injection via ingested content | High impact, real likelihood | §10.1 — the approval gate is architecture, not a feature. |
| Recommendation quality disappoints early (cold start: thin data, no feedback history) | Medium | Expected. Ship calendar-only recs first; quality compounds as connectors and accept/dismiss history accrue. Evals keep the floor from dropping. |

## 12. MVP build sequence

Every step ships something visible; the riskiest novel piece (the agent) arrives only
after the data layer it depends on is real.

1. **Walking skeleton:** Compose up (web/api/worker/pg/redis) → Clerk login
   (allowlisted) → API healthcheck → deployed end-to-end on day one.
2. **Calendar connector:** poll → Redis Stream → `events` + `calendar_events` →
   calendar evidence widget. Includes the reconnect-Google flow.
3. **Recommendation agent v1:** daily cron → `recommendations` with evidence →
   top-of-page card with accept/dismiss. **Read-only — no actions.** Eval suite lands
   with it.
4. **Gmail connector:** inbox-aware recommendations + inbox-triage evidence widget.
5. **Approval flow + first external action** (create calendar event), via
   `proposed_actions` + `interrupt()`.

Deferred until the MVP earns it: Pub/Sub push ingestion, multi-agent subgraphs,
embeddings/semantic search, habits/metrics/finance domains, weekly-horizon tuning,
mobile, multi-user.
