# E3 Setup: Google Calendar connector (~15 minutes, one time)

> These are the only E3 steps code cannot do. Everything below produces
> three environment variables; once they're set and the stack restarts, the
> **Connect Google Calendar** button on the dashboard does the rest.

## 1. Google Cloud project + Calendar API (~5 min)

1. Go to [console.cloud.google.com](https://console.cloud.google.com) →
   project picker → **New project**. Name it `life-dashboard-os` (anything
   works). No billing account is needed for the Calendar API.
2. **APIs & Services → Library** → search **Google Calendar API** → **Enable**.

## 2. OAuth consent screen (~5 min)

1. **APIs & Services → OAuth consent screen** (Google may call this
   "Audience" / branding setup in the newer console).
2. User type: **External** (the only choice without a Workspace org), then:
   - App name: `Life Dashboard OS`; support email: your Gmail.
   - Scopes: you can skip adding scopes here — the app requests
     `calendar.readonly` at authorization time.
   - **Test users: add your own Gmail address.** This is the step people
     miss; without it Google blocks the sign-in with "app not verified".
3. Leave the app in **Testing** mode — do not submit for verification.

> **Testing-mode reality (by design, not a bug):** Google expires refresh
> tokens after **7 days** in testing mode. Once a week the dashboard will
> show *"Calendar disconnected — Reconnect"*; one click and two consent
> screens later, sync resumes. The alternative (app verification) is not
> worth it for a single-user personal tool.

## 3. OAuth client credentials (~2 min)

1. **APIs & Services → Credentials → Create credentials → OAuth client ID**.
2. Application type: **Web application**, name `life-dashboard-local`.
3. **Authorized redirect URIs** — add exactly:

   ```
   http://localhost:8000/api/v1/google/callback
   ```

4. Create → copy the **Client ID** and **Client secret**.

## 4. Environment (~2 min)

Generate the token-vault key:

```sh
python -c "import secrets,base64;print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Create/extend the **repo-root `.env`** (compose feeds api + worker from it):

```
GOOGLE_CLIENT_ID=<client id>.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=<client secret>
TOKEN_ENCRYPTION_KEY=<generated key>
```

Running the API natively instead of in compose? Put the same three lines in
`apps/api/.env`.

Restart the stack: `docker compose up -d api worker`.

## 5. Connect and verify (~1 min)

1. Open `http://localhost:3000` → Calendar section → **Connect Google
   Calendar** → pick your account → allow read-only calendar access.
2. You land back on the dashboard; the initial backfill (−14/+30 days) runs
   inline, so events should be visible immediately.
3. Acceptance checks (docs/mvp.md criteria 2 & 3, on the local stack):
   - [ ] Create/move/delete an event in Google Calendar → dashboard reflects
         it within **5 minutes** (worker polls; `docker compose logs worker`)
   - [ ] Re-running sync or seed never duplicates rows
   - [ ] Revoke access at
         [myaccount.google.com/permissions](https://myaccount.google.com/permissions)
         → within one poll the amber **Reconnect** banner appears → reconnect
         → sync resumes with no manual database surgery

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| "app not verified" block at consent | Your Gmail isn't in **Test users** (step 2) |
| `redirect_uri_mismatch` | Redirect URI in step 3 doesn't match exactly (scheme/port/path) |
| Connect button → 503 | One of the three env vars is missing where the API runs |
| "Google returned no refresh token" | Re-consenting an already-authorized app: remove access at myaccount.google.com/permissions, reconnect |
| Reconnect banner weekly | Expected in testing mode (see §2 note) |
| Widget says "not configured" after setting `.env` | Stack not restarted, or vars in the wrong file (compose reads repo root) |
