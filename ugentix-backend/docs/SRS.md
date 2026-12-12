# UGENTIX — Software Requirements Specification

Status of this document: written against the code in this repository at commit 6f2e1fe. Every diagram and every
requirement below names the module that implements it. Where a requirement is not met, the row says so instead of
describing what was intended.

Legend used throughout:

- **verified** — exercised in this environment and the result is quoted somewhere in this document.
- **implemented, unverified** — code exists and unit/integration tests cover it, but it was not exercised against
  the live service it depends on.
- **partial** — some of the requirement is real, the rest is missing and named.
- **not implemented** — absent. Nothing here pretends otherwise.

---

## 1. Overview

UGENTIX takes one product URL, drives a real Chromium browser through the site with four AI visitor agents, detects
defects with deterministic checks plus model-written analysis, captures screenshot evidence, builds a behaviour
graph, researches the market from cited sources, derives customer segments and an ideal-customer hypothesis, writes
an evidence-linked marketing plan, solves an improvement plan with an exact solver, and presents all of it on one
report surface. A finished run can be repeated and the two runs compared.

It is a single FastAPI process that serves both the JSON API and the built React UI, storing state in SQLite (or
PostgreSQL when `DATABASE_URL` says so).

## 2. Functional requirements

| # | Requirement | Where it lives | Status |
|---|---|---|---|
| F1 | Start a full analysis from a URL alone; no category, audience, competitors, personas or budgets typed in | `app/routers/tests.py::submit_quick_test`, `ugentix-frontend/src/pages/tests/NewTestPage.tsx` | verified (live run started from a URL only) |
| F2 | Product discovery: title, headings, links, forms, goals derived from the page | `app/routers/tests.py::derive_goals`, `ai_engine/agents/base.py::page_state` | verified |
| F3 | Persona generation, four agents, each with its own beliefs, patience and give-up rule | `ai_engine/cognitive/*`, `ai_engine/agents/*` | verified (all four agents ran) |
| F4 | Real Playwright browser with per-step screenshots and element highlighting | `ai_engine/browser.py`, `ai_engine/detector.py` | verified (screenshot served back over HTTP, 200 image/png) |
| F5 | Deterministic detectors: broken links, missing labels, missing lang, heading skips, keyboard traps, console errors, failed requests, repeated failures, performance | `ai_engine/detector.py`, `ai_engine/performance.py` | verified |
| F6 | Model-written issue analysis and recommendations grounded in the captured evidence | `ai_engine/llm/analysis.py` | partial: recommendations were written on the live run but came back empty for two sampled issues when the provider was rate limited; the field carries `recommendation_error` in that case |
| F7 | Gemini primary, Groq automatic fallback, circuit breaker, backoff, cost and token accounting, state preserved across a switch | `ai_engine/llm/manager.py`, `ai_engine/llm/providers/*` | verified (a live run switched provider mid-run; tokens and switches recorded) |
| F8 | No mock data on a production path | `app/engine/` holds only the real engine; the test double lives in `tests/_doubles/` and is not importable from `app/` | verified by inspection and by `ENGINE_MODE` accepting only `real` |
| F9 | Behaviour graph with real algorithms (PageRank, betweenness, articulation points, communities, coverage) | `ai_engine/graph/*`, `ai_engine/intelligence/graph_reasoning.py` | implemented, unverified against a large site |
| F10 | Live market research with citations, retrieval timestamps and source tiers | `ai_engine/market/*`, `app/routers/market.py` | implemented, unverified with a live search key in this environment (the Tavily key was materialised after the last market call) |
| F11 | Customer segmentation and ICP hypotheses from retrieved evidence, with the fallback documented | `ai_engine/intelligence/market_rag.py`, `ai_engine/semantic/*` | implemented, unverified (needs scikit-learn or hdbscan for the density path; the lexical fallback is tested) |
| F12 | Marketing plan where every proposal cites a market evidence id and a real finding id, or is dropped | `ai_engine/intelligence/strategy.py` | implemented, unverified live (needs market evidence plus a model call); unit-tested rejection rules |
| F13 | Mathematical optimisation: CP-SAT model, pure-Python exact solver, Pareto and sensitivity, dependency ordering, infeasibility handling | `ai_engine/optimize/*`, `ai_engine/intelligence/optimization.py` | implemented; solver tests pass; a dependency-ordering defect found in review is fixed |
| F14 | Single unified report surface with evidence, graph, market, ICP, plan, strategy and roadmap | `ugentix-frontend/src/pages/reports/*` | partial: the sections exist but are not yet consolidated under one 12-section index |
| F15 | Re-test and compare: fixed / unresolved / new / unverified, without overwriting the earlier run | `ai_engine/intelligence/retest.py`, `POST /api/simulations/{id}/retest`, `RetestCard.tsx` | verified by API test and by the frontend build |
| F16 | Authenticated screenshot delivery to the UI | `GET /api/issues/{id}/evidence/{file}`, `components/issues/EvidenceImage.tsx` | verified |
| F17 | Arabic-first UI with no English leaking into it | `ugentix-frontend/src/i18n/*`, `tests/arabic_guard.py` | verified (guard clean across 17 routes) |
| F18 | Evaluation framework comparing LLM-only, graph-guided and full-system configurations | `ai_engine/intelligence/evaluation.py`, `/evaluation` page | partial: the comparison runs over one stored run; export to a file is not implemented |
| F19 | Research export (configurations, results, cost, tokens) | — | not implemented |

## 3. Non-functional requirements

| # | Requirement | Implementation | Status |
|---|---|---|---|
| N1 | No silent degradation: a missing provider, a missing browser or a failed stage is reported | `app/routers/tests.py` refuses to start without a usable LLM or browser; the engine records `incomplete` and notes | verified |
| N2 | SSRF protection: no private targets, no redirect into a private address, per-request guard in the browser | `ai_engine/security.py`, `ai_engine/browser.py::_guard` | verified by unit tests |
| N3 | External page content treated as untrusted data, never as instructions | `ai_engine/policy.py`, prompts in `ai_engine/llm/prompts.py` | implemented |
| N4 | Bounded execution: step limits, time budget, call budget, cancellation, checkpoints | `ai_engine/engine.py::LIMITS`, `checkpoint.py`, `POST /simulations/{id}/stop` | verified (a run stopped on its own budget and recorded it) |
| N5 | Secrets never in the repository; a complete `.env.example` | `ugentix-backend/.env.example`, `deploy.env.example` | verified by inspection |
| N6 | Runs without custom model training | pre-trained LLM + embeddings + NetworkX + CP-SAT only | verified by dependency inspection |
| N7 | Windows startup without a Python toolchain on the target machine | `start-ugentix.bat`, `launcher.ps1` (creates the venv, installs, opens the browser) | implemented, unverified here (no Windows host) |

## 4. System architecture

One process, three layers:

- **Frontend** (`ugentix-frontend/`): React + Vite, built into `ugentix-backend/frontend_dist` and served by the API.
- **API and persistence** (`ugentix-backend/app/`): FastAPI routers, SQLAlchemy models, a runner that owns the
  background thread for each simulation, and serialisers that shape every response.
- **Engine** (`ugentix-backend/ai_engine/`): browser, agents, detectors, LLM layer, graph, market, intelligence,
  optimiser. It talks to the backend through the `EventSink` protocol only (`app/engine/base.py`).

### 4.1 Context diagram

```mermaid
flowchart LR
  U[Analyst] -->|URL| S[UGENTIX]
  S -->|HTTP| T[Target website]
  S -->|chat completion| G[Google Gemini]
  S -->|fallback completion| Q[Groq]
  S -->|search + fetch| V[Tavily / Gemini grounding]
  S -->|citations, evidence| U
```

### 4.2 Data flow (level 1)

```mermaid
flowchart TD
  A[URL submitted] --> B[Product discovery]
  B --> C[Persona generation]
  C --> D[Browser run: 4 agents]
  D --> E[Deterministic detectors]
  D --> F[Screenshots per step]
  E --> G[Findings]
  F --> G
  G --> H[Behaviour graph]
  G --> I[Model analysis + recommendations]
  H --> J[Market research]
  J --> K[Segments and ICP]
  K --> L[Marketing plan, evidence-linked]
  G --> M[Optimiser: CP-SAT]
  L --> M
  M --> N[Report + roadmap]
  N --> O[Re-test and compare]
  O --> G
```

### 4.3 Use case diagram

```mermaid
flowchart LR
  A[Analyst]
  A --> U1[Start full analysis from a URL]
  A --> U2[Watch the run live]
  A --> U3[Open an issue and its screenshot]
  A --> U4[Read market, ICP and marketing plan]
  A --> U5[Read the optimised roadmap]
  A --> U6[Re-test and compare]
  A --> U7[Stop a run]
  S[System] --- U1
  S --- U2
```

### 4.4 Class diagram (core domain)

```mermaid
classDiagram
  class User { user_id, email, full_name, settings }
  class Application { application_id, application_name, target_url }
  class Simulation { simulation_id, simulation_status, test_configuration, report_summary }
  class Issue { issue_id, code, severity, page_url, evidence, recommendation }
  class Notification { notification_id, kind, read }
  class Engine { run(config, sink, should_stop) }
  class EventSink { agent_status, action, issue, metric, feedback, report }
  User "1" --> "*" Application
  Application "1" --> "*" Simulation
  Simulation "1" --> "*" Issue
  Simulation --> Engine
  Engine --> EventSink
```

### 4.5 Sequence diagram: one full analysis

```mermaid
sequenceDiagram
  participant UI
  participant API
  participant Runner
  participant Engine
  participant Browser
  participant LLM
  participant Market
  UI->>API: POST /api/tests/quick {target_url}
  API->>API: refuse if no browser or no LLM
  API->>Runner: start_simulation(id)
  Runner->>Engine: run(config, sink, should_stop)
  Engine->>Browser: open, navigate, act
  Engine->>LLM: next step, analysis, report text
  LLM-->>Engine: decision (or failover to Groq)
  Engine->>Browser: screenshot on detection
  Engine-->>Runner: report summary + issues
  Runner->>Market: research (evidence, citations)
  Runner->>Runner: intelligence bundle + strategy + plan
  Runner->>Runner: re-test comparison when previous_simulation_id
  UI->>API: GET /api/reports/{id}
  API-->>UI: report, findings, evidence URLs, plan
```

### 4.6 Collaboration diagram: components and their contracts

```mermaid
flowchart LR
  R[tests router] -->|config| RU[runner]
  RU -->|EventSink| E[engine]
  E -->|sink.issue| DB[(SQLite)]
  E -->|evidence files| FS[evidence dir]
  RU -->|summary| DB
  RU -->|findings, evidence| IN[intelligence.analyse]
  IN --> OPT[optimize.solve]
  IN --> RAG[market_rag]
  RU -->|strategy| ST[intelligence.strategy]
  API[reports router] -->|reads| DB
  API -->|serves| FS
```

## 5. Database structure

| Table | Key columns | Notes |
|---|---|---|
| `users` | `user_id`, `email`, `password_hash`, `settings` | one row per account |
| `password_resets` | `token`, `user_id`, `expires_at` | single-use reset tokens |
| `applications` | `application_id`, `user_id`, `target_url` | one row per product under test |
| `simulations` | `simulation_id`, `test_configuration` (JSON), `report_summary` (JSON), `journey_steps` (JSON), `agent_events` (JSON) | the whole run lives here; the previous run id travels inside `test_configuration` |
| `issues` | `issue_id`, `code`, `severity`, `page_url`, `evidence` (JSON), `recommendation` | one row per finding |
| `notifications` | `notification_id`, `user_id`, `kind`, `read` | run finished / failed notices |

Tables are created by `Base.metadata.create_all` at startup; there is no migration tool, so a schema change on an
existing database needs a manual step.

## 6. API

All routes are under `/api` and require a bearer token except signup/login/health.

- `POST /auth/signup`, `POST /auth/login`, `POST /auth/forgot-password`, `POST /auth/reset-password`
- `GET /profile`, `PUT /profile`, `POST /change-password`, `GET|PUT /settings`, `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`
- `GET /dashboard`, `GET|POST /applications`, `GET|PUT|DELETE /applications/{id}`, `GET /applications/{id}/simulations|issues|stats`
- `POST /tests` (full configuration), `POST /tests/quick` (URL only)
- `GET /simulations`, `GET /simulations/{id}`, `GET /simulations/{id}/live`, `POST /simulations/{id}/stop`, `POST /simulations/{id}/retest`, `GET /analytics/simulations`
- `GET /reports`, `GET /reports/{id}`, `GET /reports/{id}/intelligence`
- `GET /issues`, `GET /issues/{id}`, `GET /issues/{id}/evidence/{filename}`
- `GET /market/store/{application_id}`, `GET /market/capabilities`, `POST /market/research`
- `GET /capabilities` (what this deployment can actually do: browser, LLM, search)

## 7. Installation and configuration

```bash
cd ugentix-backend
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env                             # fill GEMINI_API_KEY, GROQ_API_KEY, GROQ_MODEL, TAVILY_API_KEY
python -m uvicorn app.main:app --port 8000
```

On Windows, `start-ugentix.bat` runs `launcher.ps1`, which creates the environment, installs the dependencies,
copies `.env.example` to `.env` on first run, opens it in Notepad, and then serves the app on
`http://127.0.0.1:8000`.

Required variables: `SECRET_KEY`, `GEMINI_API_KEY` (or a Groq key), `GROQ_MODEL` when Groq is the fallback.
`LLM_MODE=require` refuses to start a run without a usable model instead of silently using rules.
`UGENTIX_STRICT_REAL_DATA=1` refuses fabricated market data. The full list is in `ugentix-backend/.env.example`.

## 8. Research evaluation methodology

`ai_engine/intelligence/evaluation.py` compares three configurations over the same stored run: the detector output
is held fixed (detection happens in the browser and is not re-run by the harness), and what changes is the order
pages are judged in, how defects are weighted, and how the fix plan is chosen. Reported metrics: findings selected,
severity-weighted coverage, plan feasibility, and a fingerprint hash so a run can be reproduced.

Honest limits: this is not a detection benchmark. Precision and recall against a benchmark defect set are only
available on `tests/sample_site.py`, whose planted defects are listed in `SAMPLE_SITE_TRUTH`. Nothing here claims
scientific novelty.

## 9. Known limitations and exact blockers

1. **Free-tier provider quota.** A four-agent run asks for far more model calls than the free Gemini tier allows in
   a burst. Runs degrade honestly (agents stop, the report says so) but a demonstration run should use a paid key or
   fewer agents.
2. **Market and strategy paths are unverified live.** The code paths exist and are unit-tested; the last live market
   call in this environment happened before the search key was available.
3. **Unified dashboard is partial.** The report page carries every section but not yet the single twelve-section
   index the specification asks for.
4. **Evaluation export is missing.** The comparison is computed and displayed; exporting it to a file is not built.
5. **No migration tool.** A schema change requires a manual step on an existing database.
6. **Windows launcher unverified here.** It is PowerShell that creates a venv and opens a browser; it was not run on
   Windows in this environment.
7. **Single-process runner.** One background thread per run and one browser per run; a queue is the next step for
   more than a handful of concurrent users.
