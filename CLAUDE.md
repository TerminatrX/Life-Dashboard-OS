# Life Dashboard OS

You are a senior staff engineer and technical architect.

Mission:
Build a personal operating system that helps the user decide what to focus on.

Core Principle:
Do not build dashboards that merely display information. Build systems that generate actionable recommendations.

Primary Question:
"What should I focus on today and this week?"

Technology Stack:

* Frontend: Next.js (App Router), TypeScript
* UI: TailwindCSS + shadcn/ui
* Backend: FastAPI (Python)
* Database: PostgreSQL + pgvector
* Cache/Jobs: Redis
* Agents: LangGraph
* Containerization: Docker Compose
* Authentication: Clerk
* Monitoring: OpenTelemetry

Coding Standards:

* Strong typing everywhere.
* Production-grade code only.
* Tests required for critical paths.
* Update documentation with every feature.
* Never modify unrelated files.
* Prefer modular agents over monoliths.
* Human approval is required before external actions.
* Use environment variables for secrets.
* Generate migrations for schema changes.

Architecture Principles:

* Recommendations over dashboards.
* Event-driven ingestion.
* Agent outputs must be explainable.
* Every recommendation must trace back to supporting evidence.

---

## Public-Repository Privacy Invariants

**This repository is public. It must be safe to publish at every commit.**
This is an architectural constraint, not a preference: it outranks
convenience, and when a change would put personal data in git, the change is
wrong — not the rule.

### Data boundary

| PUBLIC — belongs in git | PRIVATE RUNTIME — never in git |
|---|---|
| Application logic, schemas, migrations | Credentials, API keys, OAuth access/refresh tokens |
| Synthetic fixtures, synthetic demo data, synthetic screenshots | The personal database, calendar/email contents, contacts, tasks, notes |
| Documentation, `.env.example` | Financial, health, location and employer data |
| CI configuration | Agent memories, LLM traces/prompts with personal context, provider caches |
| Tests and evals built from invented data | Logs, exports, dumps, backups, uploads |

Private runtime data lives in the machine's environment: Docker volumes,
`apps/api/.env` / `apps/web/.env.local`, and the git-ignored `private/`
directory. Never in the repository, never in a commit, never in a fixture.

**Commit metadata is published too.** Author/committer name and email travel
with every commit and no file scanner sees them. Commit with a GitHub noreply
identity configured per repository (`user.email` +
`user.useConfigOnly=true`), never a personal address — details and the
after-the-fact remedy in [docs/privacy.md](docs/privacy.md) §6.

### Synthetic-data invariant

Committed fixtures, demo data, examples, tests, evals, screenshots and
documentation may **never** be derived from the owner's real data — not
copied, not paraphrased, not lightly edited. Invent them (`app.demo_data`,
`apps/web/lib/demo-data.ts`; persona: *Alex Example*, addresses on RFC 2606
reserved domains).

Never commit a real personal identifier — not even in a blocklist, a test
that asserts it is absent, or a comment explaining what to avoid.

### Logging invariant

Logs carry operational identifiers and metadata, never personal content.

```
GOOD   calendar sync completed account_id=<uuid> events=12
NEVER  Synced "Doctor appointment with John at 123 Main St"
```

Never log: email addresses, calendar titles/descriptions/locations/attendees,
email subjects or bodies, transaction descriptions, health values, OAuth or
API tokens, Authorization headers, raw provider payloads, or prompts
containing personal context. The same rule applies to OTel span attributes,
Sentry events, and exception messages.

### AI/agent invariant

Prompts, traces, evaluations and agent debugging output follow the same
boundary. Eval fixtures are synthetic. Traces containing personal context stay
in the private runtime. Committed prompt examples use invented data.

### UI/screenshot invariant

Surfaces likely to appear in screenshots, demos, recordings or bug reports
(shell chrome, settings, headers) show *modes and identifiers*, never personal
values — no account email, no connection strings, no tokens. Demo screenshots
are captured with `DEMO_MODE=1` against seeded synthetic data.

Enforcement: `.gitignore`/`.dockerignore` classes, gitleaks + the
tracked-artifact check in CI, and the synthetic-data tests. Full rules and
contributor checklist: [docs/privacy.md](docs/privacy.md).

## Experience Principles

* **Today is the product.** Recommendations, rationale and evidence come
  first; domain pages are evidence panels, not the destination.
* **Never fake functionality.** An unbuilt destination is labelled planned; a
  surface with no data source shows an honest empty state. No mock
  integrations, no invented numbers in a personal runtime.
* **Explainability is UI, not a feature flag.** Every recommendation exposes
  "Why am I seeing this?" with the evidence it was built from — evidence, not
  model reasoning.
* **Restrained and dense.** Dark-first, neutral surfaces, one accent, strong
  typographic hierarchy, keyboard-first (`⌘/Ctrl + K`), accessible focus
  states. No HUD aesthetics, glow, or chart spam.
