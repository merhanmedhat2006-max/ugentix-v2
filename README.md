---
title: UGENTIX
emoji: 🧪
colorFrom: indigo
colorTo: pink
sdk: docker
app_port: 7860
pinned: false
---

<!-- The block above is the Hugging Face Space header: a Docker Space reads it to know the SDK and the port.
     It is inert everywhere else. -->

# UGENTIX: backend + AI Engine + frontend (integrated)

```
ugentix-backend/   FastAPI backend + ai_engine/ (the AI Engine: 4 agents, Playwright, journey tracker, issue detector,
                   performance monitor, report generator)
ugentix-frontend/  React/Vite frontend, already switched to the real backend (.env) and with the real-backend service files
e2e/ui_e2e.py      browser-driven check of the whole flow
```
For production there is a one-host Docker setup (backend + frontend + PostgreSQL) in `docker-compose.yml`;
see `DEPLOY.md`. Safeguards: `ugentix-backend/ai_engine/README.md`.

## The agents are LLM-driven

Each agent asks a model what to do next, every step: the model sees the page (URL, title, headings, visible text and a
numbered list of links, buttons and fields) and answers one action (click / type sample text / scroll / back / Tab /
finish). The issue analysis, the agents' feedback and the report's executive summary and "fix first" list are written by
the model too. Each agent also accepts a **custom persona** in the wizard.

Default model: **Gemini 2.5 Flash**. Put the key in `ugentix-backend/.env` (never in chat or in the frontend):

```
GEMINI_API_KEY=your-key-here        # from https://aistudio.google.com/apikey
LLM_MODEL=gemini-2.5-flash          # optional, this is the default
LLM_ANALYSIS_MODEL=                 # optional: separate model for the report (default: same Flash model)
```

Without a key the same engine runs its rule-based agents, so everything still works and the tests need no key. The
report shows which mode ran, and the wizard's simulation-settings step shows the mode the backend will use.
Provider, model, timeout, call budget and the analysis model are environment variables; see
`ugentix-backend/ai_engine/README.md`.

## Run (Windows PowerShell notes in brackets)
```bash
# 1. backend
cd ugentix-backend
python -m venv .venv && source .venv/bin/activate        # [.venv\Scripts\Activate.ps1]
pip install -r requirements.txt
playwright install chromium                              # one time
cp .env.example .env                                     # [copy .env.example .env]
#   then edit .env: GEMINI_API_KEY=... to run the agents on Gemini 2.5 Flash (optional; without it they run on rules)
python -m uvicorn app.main:app --port 8000

# 2. frontend (second terminal)
cd ugentix-frontend
npm install
npm run dev                                              # http://localhost:5173
```
Open http://localhost:5173, sign up, add an application, choose **New Test**, pick agents, add goals, submit, then watch **Simulation -> Live**
and open the **Report**.

Try it without any website of your own: in a third terminal run `python tests/sample_site.py` inside `ugentix-backend`, set
`ALLOW_PRIVATE_TARGETS=true` in `.env` (restart the backend) and add `http://127.0.0.1:8765` as the application URL.
Private/localhost targets are blocked otherwise.

Tests: `cd ugentix-backend && python -m pytest -q` (58 tests; the LLM tests use a mock provider, no key and no network). Frontend: `npm run build` (type-check + build).
Frontend `.env` (already set): `VITE_AUTH_MODE=real`, `VITE_DATA_MODE=real`, `VITE_API_URL=http://localhost:8000`. Set both modes to `mock` to get the old demo UI.

## Deploy

`docker-compose.yml` + `DEPLOY.md` run the whole stack (frontend, backend, PostgreSQL) on one host with health
checks, SSRF protection and capacity limits. `cp deploy.env.example .env`, fill in secrets, `docker compose up -d --build`.

## Team

Rewan, Merhan, Rowan, Hanaa.
