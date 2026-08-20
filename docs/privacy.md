# Privacy & the public-repository boundary

> Status: enforced · Established in E2.5 · Last updated: 2026-08-20
>
> The rules live in [CLAUDE.md](../CLAUDE.md); this document explains them,
> shows how they are enforced, and gives the checklists.

## 1. The constraint

This repository is **public**. The application it contains is generic
open-source software. The data it operates on is one person's life: calendar,
tasks, and eventually email, finances, health and home.

Those two facts only coexist because of a hard boundary:

```
        PUBLIC REPOSITORY                     PRIVATE RUNTIME
  ─────────────────────────────         ─────────────────────────────
  application code                      credentials, API keys
  database schema + migrations          OAuth access/refresh tokens
  API contracts                         the personal Postgres database
  documentation                         calendar/email content, contacts
  synthetic demo data + fixtures        tasks, notes, goals
  synthetic screenshots                 financial, health, location data
  CI configuration                      agent memories, LLM traces
  .env.example                          logs, exports, dumps, backups
```

Nothing crosses right-to-left. Ever. Not in a fixture, not in a test, not in a
screenshot, not in a commit message, not "temporarily".

## 2. Where private data actually lives

| Thing | Location | Notes |
|---|---|---|
| Database (events, tasks, tokens) | Docker volume `pgdata` | Never dumped into the repo; `docker compose down -v` destroys it |
| API/worker secrets | `apps/api/.env` (native) or repo-root `.env` (compose) | Both git-ignored; compose reads the root file for `${...}` interpolation only |
| Web configuration | `apps/web/.env.local` | Git-ignored |
| OAuth tokens | `connected_accounts.{access,refresh}_token_enc` | AES-GCM ciphertext; the key exists only in the API/worker environment |
| Local scratch, exports, private notes | `private/` | Git-ignored directory reserved for exactly this; create it when you need it |
| Agent traces, provider caches (future) | `private/` or an external service | The same boundary applies to LLM traces |

No application code reads or writes `private/` yet — it is a documented
destination so that when the need arrives (an export command, a memory store),
nobody has to invent a location under time pressure.

## 3. Synthetic data

Everything committed that *looks* like personal data must be invented.

- Persona: **Alex Example**. Email addresses use RFC 2606 reserved domains
  (`example.com`, `.invalid`, `localhost`).
- Sources of truth: `apps/api/src/app/demo_data.py` (calendar + tasks) and
  `apps/web/lib/demo-data.ts` (recommendation examples).
- Content is deliberately generic: *Product planning*, *Gym*, *Deep work*,
  *Review project proposal*, *Renew vehicle registration*.

**Never** generate fixtures, tests, evals, examples, screenshots, README
content or mock API responses from real runtime data — including "anonymised"
versions of it. Anonymising one person's calendar is not anonymisation; the
shape alone identifies them.

Enforced by `apps/api/tests/test_demo_data.py` and
`apps/web/lib/demo-data.test.ts`: both scan the fixture corpus for
non-reserved email addresses and phone-shaped strings.

## 4. Logging and redaction

```
GOOD   calendar sync completed account_id=1f0c… events=12
GOOD   account 1f0c… needs reconnect: invalid_grant
NEVER  Synced "Doctor appointment with John at 123 Main St"
NEVER  created owner user (alex@…)
```

Never log: email addresses, calendar titles/descriptions/locations/attendees,
email subjects or bodies, transaction descriptions, health values, OAuth or API
tokens, `Authorization` headers, raw provider payloads, or LLM prompts
containing personal context.

Practical rules:

1. Log **ids and counts**, not content: `account_id`, `event_id`, `events=12`.
2. Exception messages are logs too — never interpolate a payload into one.
3. `logger.exception` prints a traceback; make sure those frames cannot carry
   personal values (HTTP client tracebacks include URLs, not bodies — keep it
   that way by never putting content in a URL).
4. The same applies to OTel span attributes and Sentry events (E6 adds
   scrubbers; the discipline starts now).

Enforced for the seed path — the one place that legitimately handles the
owner's address — by
`apps/api/tests/test_seed.py::test_seed_never_logs_an_email_address`. Other
paths are covered by review against this document.

## 5. Secret management

- Secrets are environment variables. No tracked file contains one, and
  `.env.example` documents variable *names* with empty or dummy values.
- Generate the token-vault key locally ([setup-google.md](setup-google.md));
  it never leaves the machine.
- If a secret is ever committed: **rotate it first**, then remove it. Deleting
  the file does not remove it from git history, and a public repository must be
  assumed to have been cloned and indexed within minutes.
- History rewrites (`git filter-repo`) are a deliberate, manual, coordinated
  operation — never an automatic "fix".

## 6. Git metadata is part of the public surface

The files are only half of what a public repository publishes. Every commit
also carries **author and committer identity** — name and email — plus commit
messages and tags. `git log`, the GitHub UI, the API, and every clone expose
them, and no file-content scanner looks at them. Treat commit metadata as
published data with the same rules as everything else.

What this means in practice:

- **Commit with an address you are willing to publish.** GitHub issues every
  account a noreply address of the form
  `ID+username@users.noreply.github.com` (find yours under *Settings → Emails*,
  or read it from the API: `gh api user --jq '"\(.id)+\(.login)@users.noreply.github.com"'`).
  Commits made with it are still attributed to your account, and your real
  address stays private.
- **Configure it per repository, not globally**, so unrelated work is
  unaffected:

  ```sh
  git config --local user.name "your-github-username"
  git config --local user.email "ID+username@users.noreply.github.com"
  git config --local user.useConfigOnly true   # never guess an identity again
  ```

  `user.useConfigOnly=true` is the important one: without it, git happily
  invents an identity from the OS username and hostname and commits it.
- **Enable *Keep my email address private* and *Block command line pushes that
  expose my email*** in GitHub's email settings. The second one turns this from
  a discipline problem into a mechanical one.
- **Third-party trailers** (`Co-Authored-By:` for tools and services) are fine
  to keep — they identify software, not the owner. Rewrite them only if they
  carry personal data.
- **Fixing it after the fact means rewriting history.** Author metadata cannot
  be edited in place: it is part of each commit's hash. The remedy is a
  deliberate `git filter-repo` identity rewrite followed by a force-update of
  every affected public ref — plus the knowledge that anything already cloned,
  forked, cached or indexed keeps the old metadata. Back up locally
  (`git bundle create … --all`) before rewriting, and never publish that backup.

Contributors who would rather not expose a personal address: use your GitHub
noreply address as above. Pull requests are accepted with noreply identities;
nothing in this project needs a reachable email.

## 7. Safe screenshots and documentation

1. Seed synthetic data: `pnpm seed`.
2. Start the web app with `DEMO_MODE=1` (PowerShell: `$env:DEMO_MODE='1';
   pnpm dev`).
3. Confirm the shell shows the **Demo data** badge and the persona name.
4. Capture. Never capture a personal runtime — and never crop personal data out
   of a screenshot instead of retaking it in demo mode (crops leave metadata,
   and scrollbars leak counts).

The application never renders the account email in its own chrome
(`apps/web/components/shell/account-chip.tsx`), so shell screenshots are safe
by construction — but the *content* of a personal runtime is not.

## 8. What contributors must never commit

- `.env` files of any kind (except the documented `*.example` templates)
- OAuth client downloads (`client_secret*.json`), `credentials.json`,
  service-account keys, token caches (`*token*.json`, `token.pickle`)
- Key material: `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_rsa*`
- Databases and dumps: `*.db`, `*.sqlite*`, `*.dump`, `*.sql.gz`, `*.bak`
- Logs (`*.log`, `logs/`), traces, exports, backups, `private/`
- Real names, addresses, phone numbers, employers, account numbers, balances,
  health values or calendar contents — in code, tests, fixtures, comments,
  commit messages or issue text
- A real identifier inside a blocklist, or inside a test asserting it never
  appears
- A personal email address or real name in **commit metadata** — see §6; commit
  with a GitHub noreply identity instead

## 9. How it is enforced

| Control | Where | Catches |
|---|---|---|
| Ignore classes | `.gitignore`, `.dockerignore` | Private files reaching the index or a build context |
| Secret scan | CI `privacy` job — gitleaks 8.30.1 over full history, `--redact` | Credential-shaped strings in any commit |
| Tracked-artifact check | CI `privacy` job — `app.tools.repo_privacy` | Whole file classes that must never be tracked |
| Synthetic-data tests | `test_demo_data.py`, `demo-data.test.ts` | Real-looking identifiers in committed fixtures |
| Seed logging test | `test_seed.py` (DB-gated) | Personal values leaking into logs |
| Commit identity | Repo-local `user.email` (GitHub noreply) + `user.useConfigOnly` | Personal identity entering commit metadata |
| Architecture | Token vault, read-only scopes, no external-write path | The blast radius when something else fails |

Run the same checks locally:

```sh
pnpm privacy                                       # tracked-artifact check
gitleaks git --redact --no-banner --exit-code 1 .  # secret scan (v8.30.1)
```

Scanners are a tripwire, not a guarantee. They catch credential *shapes*; they
cannot recognise that a calendar title is real. The boundary in §1 is what
actually protects the data — the tooling only reports when it was crossed.

## 10. Demo mode vs. personal runtime

|  | Demo (`DEMO_MODE=1`) | Personal runtime (default) |
|---|---|---|
| Identity shown | *Alex Example* + "Demo data" badge | "Owner" / "Local" — never an email |
| Calendar & tasks | Synthetic rows from `pnpm seed` (`source='demo'`) | Real rows from Google Calendar and quick capture |
| Recommendations | Clearly-labelled synthetic examples, resolved locally, nothing stored | Honest empty state until the E5 agent exists |
| External accounts | None required | Google Calendar (read-only) if connected |

Demo mode changes **presentation only** — it does not fork the read paths, and
it never invents data in a personal runtime. Remove the demo rows at any time
with `pnpm seed:clear`; real rows are untouched.
