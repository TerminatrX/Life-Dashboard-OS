# E1 Setup: Clerk auth + Vercel/Railway deploy

> **Status: deferred (owner decision, 2026-07-04).** The app is local-first
> for now — it runs on the owner's machine with `AUTH_MODE=local`, no login,
> and loopback-only ports. Nothing in this document is required to use it.
> Keep this runbook for the day the app moves to the web: following it (and
> setting `AUTH_MODE=clerk` on the API plus Clerk keys on the web app)
> activates the dormant auth + deploy path built in E1.
>
> One-time manual steps that code cannot do for you. Everything here feeds
> environment variables consumed by code that already ships in this repo.
> Order matters: Clerk first (local auth works), then deploy.

## 1. Clerk application (~10 minutes)

1. Create an application at [dashboard.clerk.com](https://dashboard.clerk.com)
   (development instance is fine to start). Enable **Email** and/or **Google**
   as sign-in options.
2. **Customize the session token** — this is the step everything hinges on.
   *Configure → Sessions → Customize session token*, set the claims to:

   ```json
   { "email": "{{user.primary_email_address}}" }
   ```

   Both the web middleware and the API allowlist key on this claim and **fail
   closed without it** — forgetting this step locks everyone out (including
   you) rather than letting anyone in. If every request 401s/redirects after
   setup, check this first (the API logs `email claim missing` warnings).
3. Optional but recommended for a single-user system: *Configure →
   Restrictions → Sign-up mode: Restricted*, so strangers cannot even create
   an account (the allowlist already denies them access).
4. Collect the values from *Configure → API keys*:
   - Publishable key → `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`
   - Secret key → `CLERK_SECRET_KEY`
   - Issuer (the "Frontend API" URL, e.g. `https://your-slug.clerk.accounts.dev`)
     → `CLERK_ISSUER`

## 2. Local development with auth

```
apps/web/.env.local            apps/api/.env
------------------------       ------------------------
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...   CLERK_ISSUER=https://your-slug.clerk.accounts.dev
NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in
OWNER_EMAIL=you@example.com    OWNER_EMAIL=you@example.com
                               SYSTEM_API_SECRET=<openssl rand -hex 32>
```

For the compose stack, put `CLERK_ISSUER`, `OWNER_EMAIL`, and
`SYSTEM_API_SECRET` in a repo-root `.env` (compose interpolates them into the
api/worker containers; a dev default exists for the system secret).

Verify locally:

- `pnpm dev` → `/` redirects to `/sign-in`; after signing in as the owner the
  dashboard renders with your email in the header.
- `curl -i localhost:8000/api/v1/me` → **401**.
- `curl -i -H "X-System-Secret: <secret>" localhost:8000/internal/ping` → 200.

## 3. Vercel (web)

1. [vercel.com/new](https://vercel.com/new) → import the GitHub repo.
2. **Root Directory: `apps/web`** (leave "Include source files outside of the
   Root Directory" enabled — the pnpm workspace needs the repo-root lockfile).
   Framework auto-detects as Next.js; `apps/web/vercel.json` pins it.
3. Environment variables: `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`,
   `CLERK_SECRET_KEY`, `NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in`,
   `OWNER_EMAIL`, and `API_URL` (the Railway api URL from step 4 — add it
   after Railway exists, then redeploy).
4. Auto-deploy from `main` is Vercel's default — no extra config.

## 4. Railway (api + worker + postgres + redis)

1. New project → **Deploy from GitHub repo**, then add four services:
   - **Postgres** and **Redis** from the Railway catalog.
   - **api**: GitHub service on this repo. In *Settings → Config file path*
     set `infra/railway/api.toml` (build + healthcheck come from that file).
   - **worker**: second GitHub service on the same repo, config file path
     `infra/railway/worker.toml`.
2. Environment variables on **api** (worker needs the same minus
   `CLERK_*`/`OWNER_EMAIL` until it calls Google in E3):
   - `ENV=production`
   - `DATABASE_URL` → reference Postgres, **but** prefix the scheme as
     `postgresql+psycopg://` (Railway emits `postgresql://`; SQLAlchemy in E2
     needs the driver name). Unused until E2 but set it correctly now.
   - `REDIS_URL` → reference the Redis service.
   - `CLERK_ISSUER`, `OWNER_EMAIL`
   - `CLERK_AUTHORIZED_PARTIES=https://<your-app>.vercel.app`
   - `SYSTEM_API_SECRET` → `openssl rand -hex 32`; same value on api and worker.
3. Generate a public domain for **api** (*Settings → Networking*) and put it
   in Vercel's `API_URL`.
4. Auto-deploy from `main` is on by default for GitHub services.

> Deviation from docs/epics.md: it names a single `infra/railway.toml`, but
> Railway config-as-code is per-service, hence `infra/railway/{api,worker}.toml`.

## 5. Acceptance check (criterion 8, on the deployed system)

- [ ] `curl -i https://<api>.railway.app/api/v1/me` → **401**
- [ ] `curl -i https://<api>.railway.app/internal/ping` → **401**;
      with the correct `X-System-Secret` header → **200**
- [ ] Visiting the Vercel URL signed-out → redirected to `/sign-in`
- [ ] Signing in with the owner email → dashboard, API status `ok`
- [ ] Signing in with any other account → "Not your dashboard" (403 page)
- [ ] Push a trivial commit to `main` → both Vercel and Railway redeploy

## Not in E1 (deliberately)

- **CORS on the API**: the browser never calls the API directly yet; the
  generated client + CORS middleware land in E2.
- **`/api/v1/me` consumed by the web app**: it exists as the proof endpoint
  for `require_user`; the dashboard still only reads the public `/healthz`.
