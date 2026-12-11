# UGENTIX Backend (FastAPI)

Backend for the UGENTIX frontend (`ugentix-frontend`). It implements exactly the service contracts the frontend
already defines in `src/services/*` and `src/types/*`, so switching the frontend from mock data to this backend needs
no UI changes.

> **Engine modes**
> `ENGINE_MODE=real` (default) runs the AI Engine in `ai_engine/`: four LLM-driven agents drive a real headless Chromium
> (Playwright) against the target URL, record the journey, detect issues, measure performance and generate the report.
> The model decides every agent step and writes the issue analysis, feedback and report text. Set `GEMINI_API_KEY` in
> `.env` for Gemini 2.5 Flash (the default); without a key the same agents run their rule-based paths.
> `ENGINE_MODE` has one valid value, `real`. The simulated demo engine and the HTTP fallback are both gone: with no
> usable browser the API refuses to start a run and says which two commands install one.
> See `ai_engine/README.md` for what the agents do, the safeguards, and the limits.

## Run it

```bash
cd ugentix-backend
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium        # one-time download of the browser the agents use
cp .env.example .env                 # Windows: copy .env.example .env
# optional but recommended: add GEMINI_API_KEY=... to .env so the agents run on Gemini 2.5 Flash
python -m uvicorn app.main:app --reload --port 8000   # "python -m" works even if uvicorn is not on PATH
```

* Interactive API docs: http://localhost:8000/docs  ·  Health check: http://localhost:8000/api/health
* Default database is SQLite (`ugentix.db`, created automatically). For PostgreSQL run `docker compose up -d` and set
  `DATABASE_URL` in `.env` (see `docker-compose.yml`). Tables are created on startup.
* Tests: `python -m pytest -q` (or `python -m unittest discover -s tests -t .`). They use a throw-away database and a local sample website with known defects; the browser tests are skipped if Chromium is not installed.

## Connect the frontend

1. Copy everything inside `frontend-integration/` over the frontend project (same paths). It replaces the eight
   `real*Service.ts` placeholders and adds `src/services/http.ts`, `src/services/errors.ts`, and `VITE_API_URL` typing.
2. In the frontend `.env`: `VITE_AUTH_MODE=real`, `VITE_DATA_MODE=real`, `VITE_API_URL=http://localhost:8000`.
3. `npm run dev`. Local `localhost` and `127.0.0.1` origins are allowed on any port by default; set `CORS_ORIGINS` to an explicit comma-separated allowlist for a separately hosted frontend or deployment.

Notes for the frontend: the token is stored by `http.ts` (sessionStorage, or localStorage with "remember me"). The current
UI has no log-out button or route guard for real mode; call `clearToken()` from `services/http.ts` to log out. The
forgot-password flow has no email service: the reset token is printed in the server log (or returned in the response when
`EXPOSE_RESET_TOKEN=true`, for local development only).

## Endpoints (all under `/api`, JSON, `Authorization: Bearer <token>` except auth)

| Area | Endpoint |
|---|---|
| Auth | `POST /auth/signup` · `/auth/login` · `/auth/forgot-password` · `/auth/reset-password` |
| Account | `GET/PUT /account/profile` · `POST /account/change-password` · `GET/PUT /account/settings` · `GET /account/notifications` · `POST /account/notifications/{id}/read` · `POST /account/notifications/read-all` |
| Applications | `GET /dashboard` · `GET/POST /applications` · `GET/PUT/DELETE /applications/{id}` · `GET /applications/{id}/simulations` · `/issues` · `/stats` |
| Tests | `POST /tests` – validates a Test Configuration, assigns `test_id`, creates the simulation and starts it (202) |
| Simulations | `GET /simulations` · `GET /simulations/{id}` · `GET /simulations/{id}/live` (poll) · `POST /simulations/{id}/stop` · `GET /analytics/simulations` |
| Reports / Issues | `GET /reports` · `GET /reports/{report_id}` · `GET /issues` · `GET /issues/{issue_id}` |
| Meta | `GET /health` · `GET /engine/info` (which AI mode/provider the engine will use; never the key) |

A report exists for every finished simulation; its id is `report_<simulation_id>`.
Errors always look like `{"error_code": "...", "message": "...", "details": {}}` (INTERFACES.md section 3).
Codes used: `invalid_credentials`, `email_taken`, `invalid_or_expired_token`, `unauthorized`, `not_found`,
`validation_error` (with `details.fields`), `not_running`, `simulation_running`, `too_many_simulations`, `server_error`.

## Layout

```
app/main.py            FastAPI app, CORS, startup (creates tables, marks interrupted runs as failed)
app/models.py          SQLAlchemy tables      app/schemas.py   request validation (same rules as the frontend)
app/routers/           one file per area      app/services/data.py   queries + JSON shapes matching src/types/*.ts
app/services/runner.py runs simulations in background threads and stores what the engine reports
app/engine/base.py     the Backend <-> AI Engine contract (EventSink, SimulationEngine)
app/engine/demo.py     DEMO engine (simulated results)
tests/                 test_logic.py (no framework needed) and test_api.py (end-to-end through the HTTP API)
```

## The AI Engine

Implemented in `ai_engine/` and selected by `ENGINE_MODE=real` in `app/engine/__init__.py` (it implements `SimulationEngine.run`
from `app/engine/base.py`). The runner stores what the engine reports; the report summary (health score, issues by severity/type,
recommendations, notes) is saved in `simulations.report_summary` and returned as `summary` by `GET /api/reports/{id}`.
A tiny startup migration adds that column to databases created before the engine existed.

## Automatic provider failover (Gemini -> Groq)

Every model call goes through one manager: `ai_engine/llm/manager.py`. Gemini is preferred; when it is rate
limited, out of quota, rejecting the key or failing, Groq answers the same request instead. Retries, backoff,
cooldowns, the circuit breaker, automatic recovery and a flap guard are all bounded, and a run's state is saved to a
checkpoint after every agent so a switch or a crash resumes from the last safe point instead of starting over.

* Specification, diagrams and every knob: `docs/SRS-provider-failover.md`.
* Set `GEMINI_API_KEY` and `GROQ_API_KEY` plus `GROQ_MODEL` (the fallback model id is configuration, never a
  constant). `.env.example` lists the rest: `UGENTIX_LLM_*` for the failover, prices for cost reporting.
* There is no mock provider and no demo engine. With no provider available a run stops with its state saved and is
  reported as incomplete; nothing invents an answer.
* Live state for the dashboard: `GET /api/engine/providers` (health, cooldowns, breaker counts, tokens, cost - no
  keys) and `POST /api/engine/providers/reset`.
* Tests: `python -m pytest -q` for everything offline, including the failure injection in `tests/test_failover.py`;
  `tests/test_live_providers.py` runs against the real APIs and skips without keys.

## Decisions to agree with the team (INTERFACES.md is silent or differs)

* INTERFACES.md has no schema for auth, accounts, applications, notifications or the dashboard; these follow the frontend's
  *proposed* types in `src/types`. Backend and frontend owners should confirm them and update INTERFACES.md.
* `error_code` is lowercase (`not_found`) to match the frontend's error codes; the INTERFACES.md example is uppercase.
* `enabled` in Agent Configuration is kept (the frontend sends it); rename to `is_enabled` on both sides together.
* Stopping a simulation ends it with status `failed` and its unfinished agents as `stopped` (the status list has no `stopped`).

## Known limits

* Local/development package, not a production deployment (see the safeguards and limits in `ai_engine/README.md`).
* Runs simulations inside the API process (threads, one Chromium per running simulation, max 5 per user). Fine for development; use a task queue for production/multiple workers.
* No migrations yet (tables are created with `create_all`); add Alembic before the schema changes in production.
* No rate limiting, email sending, or token revocation (logout is client-side). Set a real `SECRET_KEY` before deploying.
