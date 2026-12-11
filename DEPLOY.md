# Deploying UGENTIX

One host (a small VPS is enough: 2 CPU / 4 GB RAM recommended; each running simulation drives a real
Chromium, ~0.5-1 GB RAM). Everything runs in Docker: frontend (nginx), backend (FastAPI + the AI Engine),
PostgreSQL.

## 1. Prepare the host

```bash
# any recent Docker with the compose plugin works
docker --version && docker compose version

# copy this package onto the host and enter it
cd ugentix
cp deploy.env.example .env
```

Edit `.env`:

- `DB_PASSWORD` and `SECRET_KEY` — two different long random strings
  (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- `GEMINI_API_KEY` — the Google Gemini key from https://aistudio.google.com/apikey. This is what makes the
  agents LLM-driven (Gemini 2.5 Flash decides every step, and the issue analysis and report text are written
  by the model). Without it the engine still runs, in rule-based mode.

## 2. Start

```bash
docker compose up -d --build
docker compose ps            # all three services "healthy"
```

Open `http://<host>/` (port 80, or `HTTP_PORT`). Sign up, add an application, run a test.

Useful commands:

```bash
docker compose logs -f backend     # engine and API logs
docker compose restart backend     # after changing .env
docker compose down                # stop (data stays in the pgdata volume)
docker compose exec db pg_dump -U ugentix ugentix > backup.sql   # database backup
```

## 3. HTTPS (recommended once it has a domain)

Put a TLS terminator in front of the frontend container. The simplest is Caddy:

```
ugentix.example.com {
    reverse_proxy localhost:80
}
```

Then set `CORS_ORIGINS=https://ugentix.example.com` in `.env` and restart the backend. Keep
`ALLOW_PRIVATE_TARGETS=false` on any internet-facing install, otherwise the tester can be used to probe your
internal network (SSRF).

## What is already handled

- **PostgreSQL** with a health-checked startup order; the schema and the `report_summary` migration are applied
  automatically on backend startup.
- **Health checks**: `/api/health` returns 200 only when the API can reach the database (compose wires this to
  container health).
- **SSRF guard**: private/loopback/link-local/reserved targets are refused at submit time (HTTP 422), at engine
  start, and on every browser request including redirects and sub-resources. Hosts are re-resolved every 30
  seconds so a DNS record rebound mid-run is caught quickly.
- **Capacity limits**: at most `MAX_ACTIVE_SIMULATIONS` concurrent runs server-wide and
  `MAX_ACTIVE_SIMULATIONS_PER_USER` per account; extra submissions get HTTP 429.
- **Invite-gated signup**: set `SIGNUP_INVITE_CODE` in `.env` and only people you give the code to can create an
  account (the signup form asks for it). Strongly recommended before sharing a public link: the site browses
  arbitrary URLs and spends your Gemini quota.
- **No risky browsing**: the agents never type into password/card/OTP fields, never click buy/pay/delete/logout
  style controls, and never submit forms (unless explicitly enabled per test).
- The API key is only read by the backend process; it is never logged, returned by the API or written in reports.

## Honest limits of this setup

- **Single host, single backend process.** Simulations run as threads inside the backend. That is right for a
  class project or a small team; for multi-worker scale-out, move runs to a task queue (the engine interface
  stays the same).
- **DNS rebinding** is narrowed (30 s re-resolution) but not eliminated: an already-open connection is not
  re-checked. For a stricter boundary, run the backend container behind an egress firewall that only allows
  outbound 80/443 to public ranges (e.g. cloud security-group egress rules or a forward proxy).
- **Simulated users are best-effort on JS-heavy apps.** The engine renders JavaScript in a real Chromium and
  waits for the network to settle, so ordinary SPAs work; canvas apps, auth-walled flows, file uploads,
  multi-tab flows and iframes are not covered.
- **Backups are yours**: the database lives in the `pgdata` Docker volume; schedule `pg_dump` as above.
- Email is not wired: password reset uses the `EXPOSE_RESET_TOKEN` development helper, which the compose file
  keeps off. Until an email service is added, an admin resets passwords in the database.

## Option B: Hugging Face Spaces (free demo)

The repo root has `Dockerfile.spaces`: one container with the frontend, backend and Chromium, using SQLite.
On huggingface.co: New Space > Docker (blank), upload the repo (or link GitHub), and set these Space secrets:
`SECRET_KEY`, `GEMINI_API_KEY`, `SIGNUP_INVITE_CODE` (visitors need the code to sign up - keep it on, the
engine browses arbitrary URLs and spends your Gemini quota). The Space runs on port 7860 automatically.
Free CPU Spaces sleep when idle and are slower than a VPS; good for a demo link, not for many users.
