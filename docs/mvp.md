# MVP Definition: "What should I focus on today?"

> Status: approved scope · Last updated: 2026-06-11
>
> Derived from [architecture.md](architecture.md). The discipline test for every
> feature: *does the morning recommendation card get worse without it?* If no, it's
> out — even where the architecture doc's build sequence (§12) included it.

## 1. Features included

| Feature | Why it survives the test |
|---|---|
| Clerk login, owner-allowlisted | Can't deploy a copy of your calendar without it |
| **Google Calendar connector** (readonly, 5-min poll, sync tokens, idempotent upserts) | The single highest-signal data source for "today" |
| **Reconnect-Google flow** (`reauth_required` status + banner) | Testing-mode tokens expire every 7 days; without this the MVP silently breaks in week two |
| **Manual tasks** (title, due date, priority, done) — plain CRUD | "Focus" without tasks is just "read your calendar aloud." Manual entry only; no Todoist/Notion integration |
| **Recommendation agent v1**: daily 7am cron + "Regenerate" button → top 3–5 recommendations, each with rationale + evidence links. **Read-only** | The product |
| **Dismiss / Done / Accept** on each recommendation | Two buttons, one status column — and the feedback signal everything later learns from. Cheapest high-leverage feature in the system |
| Minimal eval suite (~8 fixture scenarios in CI) | The only thing that catches silent agent regressions when a prompt changes |
| Per-run + per-day token budget, hard-stop | Cron + LLM with no cap is an open tab |
| Deployed (Vercel + Railway + managed PG), Sentry + LangSmith traces | "Production-grade" floor; a localhost MVP answers nothing at 7am |

## 2. Features explicitly excluded

| Excluded | Why |
|---|---|
| **Gmail** | Biggest cut. Restricted-scope hassle, the #1 prompt-injection surface, a whole domain table — while calendar + tasks already answer the question. v1.1, not MVP |
| **Chat / conversational agent** | The question is answered by a daily run + Regenerate. No chat = no SSE streaming, no session state, no multi-turn graph |
| **External actions + approval flow** | Read-only MVP. Removes the entire `proposed_actions` / `interrupt()` machinery *and* most of the security blast radius |
| Week horizon | "Today" only. The same graph gains a parameter later — not two prompts to tune now |
| Embeddings / pgvector usage | Nothing to semantically search yet. Extension stays installed, column stays NULL |
| Habits, metrics, finance, Drive | Domains without connectors are schema fiction |
| Event-triggered agent runs | Cron + button covers the cadence |
| Mobile, multi-user, notifications/email digest | Open a browser tab |

## 3. Complexity challenges (deliberate deviations from the architecture's full design)

1. **Redis Streams: deferred.** Architecture §7 designed an internal event bus for
   *multiple* connectors and consumers. MVP has one of each. Poll → normalize → upsert
   in-process; the `Connector` interface is the seam, so Streams drop in unchanged when
   Gmail (connector #2) arrives. Redis still runs in Compose for arq (agent jobs) and
   stack parity — it just isn't a bus yet.
2. **LangGraph checkpointer: deferred.** Checkpoint/`interrupt()` exists to pause for
   approvals. A read-only MVP has nothing to pause. Keep LangGraph (mandated stack, and
   the graph shape is right); skip `PostgresSaver` until external actions land.
   LangSmith provides the traces.
3. **The graph is 3 nodes** — `gather_candidates` (pure SQL: today's events, conflicts,
   overdue/due tasks, free gaps, dismiss history) → `reason` (one Claude call, at most
   one tool loop) → `persist`. If a supervisor appears in the MVP, stop.
4. **OTel: auto-instrumentation only.** FastAPI/worker middleware on, exporting to
   LangSmith/console. No collector, no dashboards. The principle is satisfied; the ops
   project isn't started.
5. **Worker: yes, but it's the same image** with APScheduler + arq. One Dockerfile, two
   start commands. Anything fancier is theater for two cron jobs.

## 4. User flows

**Flow 1 — Daily (the product):** open dashboard → top card shows 3–5 recommendations
("Prep for the 2pm board call — it conflicts with your gym block; move the gym block ·
*evidence: [2pm event] [gym event]*") → click evidence to verify → mark Done / Dismiss
through the day.

**Flow 2 — First run (once):** Clerk sign-in → "Connect Google Calendar" → OAuth
consent → backfill (14 days back / 30 forward) → add 3–5 tasks → Regenerate → first
recommendations in under a minute.

**Flow 3 — Task capture (~10s):** quick-add field → title, due, priority → tomorrow's
7am run knows about it.

**Flow 4 — Reconnect (forced, weekly under testing mode):** token expires → banner
"Calendar disconnected — reconnect" → OAuth → sync resumes; stale-data warning shown on
the recommendation card in the meantime.

## 5. Technical milestones

| # | Milestone | Done means | Effort (focused days) |
|---|---|---|---|
| M0 | Walking skeleton: monorepo, Compose (web/api/worker/pg/redis), Clerk login, healthcheck, CI, **deployed** | Log in to a live empty dashboard | 2–3 |
| M1 | Calendar: OAuth + token vault, poll w/ sync tokens, idempotent upserts, reconnect flow, calendar widget | Live calendar data ≤5 min stale; revoke token → banner → reconnect works | 2–3 |
| M2 | Tasks: CRUD + quick-add + widget | Tasks persist and render | 1–2 |
| M3 | Agent: 3-node graph, 7am cron, Regenerate, rec card w/ evidence + Dismiss/Done, eval suite, token caps | The question gets answered every morning | 3–4 |
| M4 | Hardening: Sentry, OTel auto-instr., backfill command, backup verification | Boring-reliable | 1–2 |

**Total: ~9–14 focused days** — roughly 2–3 weeks full-time, or 4–6 weeks of evenings.
Honest solo-project tax: OAuth flows and deploy plumbing in M0–M1 always eat a day more
than planned; the agent is *not* the schedule risk, the plumbing is.

## 6. Acceptance criteria

The MVP is done when all of these hold on the **deployed** system:

1. At 07:00 local, the dashboard shows **3–5 recommendations**, each with a one-line
   action, a rationale, and **≥1 evidence link that resolves to a real event/task** —
   zero recommendations with empty evidence (enforced in code, not just prompt).
2. A calendar change in Google appears in the dashboard within **5 minutes**;
   re-running a sync or backfill **never creates duplicates**.
3. Revoking Google access produces the reconnect banner within one sync cycle;
   reconnecting restores sync with no manual DB surgery.
4. Dismissed recommendations don't reappear in the same form the next morning
   (dismiss history reaches the prompt).
5. **No code path exists that writes to any external system** — verifiable by grepping
   the executor surface, not by trusting a prompt.
6. Eval suite passes in CI, including: "flags the schedule conflict," "surfaces the
   overdue high-priority task," "every recommendation cites evidence."
7. A day's agent runs cost **< $0.50** at normal usage; the budget hard-stop is tested.
8. Only the owner's email can authenticate; an unauthenticated request to any
   user-scoped endpoint returns 401.
9. A Postgres restore from backup has been performed once, successfully, on purpose.

---

Headline cuts versus architecture §12: **Gmail out, chat out, actions out, Streams and
checkpointer deferred** — all behind seams that already exist, so nothing is rewritten
when they return. What remains is exactly one loop: calendar + tasks in → ranked,
evidenced recommendations out → accept/dismiss feeds tomorrow's run.
