# UGENTIX AI Engine

Implements the AI Engine side of `INTERFACES.md` (components 1.3-B to 1.3-G). Runs locally for development and ships with a Docker deploy
setup (see DEPLOY.md at the package root) for a one-host production install.

The four agents are **LLM-driven**: on every step the model sees the page the way a visitor does (URL, title, headings,
visible text, numbered links/buttons/fields) and chooses the next action. Issue analysis, the agents' feedback and the
report narrative are written by the model too. Without an API key the same engine runs its **rule-based** paths, so the
package works out of the box and the test suite needs no key and no network.

Default provider: **Google Gemini, model `gemini-2.5-flash`**. Provider, model and the analysis model are all
environment variables, so OpenAI, Anthropic, OpenRouter, Groq, Ollama/LM Studio (OpenAI-compatible) or a deterministic
mock can be used instead.

| Module | Role (INTERFACES.md) |
|---|---|
| `engine.py` `RealEngine` | AI Engine: builds the LLM client, runs the selected agents one after another, applies limits, writes results to the backend through the `EventSink` |
| `llm/client.py` | Provider client (Gemini / OpenAI / Anthropic / OpenAI-compatible / mock), call budget, usage counters, JSON parsing |
| `llm/prompts.py` | Personas and prompts for step decisions, page review, issue analysis, feedback, report and goal planning |
| `llm/decider.py` | Validates every model proposal before it runs (element exists, action known, no risky action, no credential entry, no leaving the site) |
| `llm/analysis.py` | LLM analysis layer: goal understanding, page review, issue rewrite, feedback rewrite, report narrative |
| `llm/mock.py` | Deterministic mock provider used by the tests (same JSON contracts, no network) |
| `agents/` | `ExplorerAgent`, `GoalOrientedAgent`, `FrustratedAgent`, `AccessibilityAgent`; each has an LLM loop and a rule-based fallback |
| `browser.py` | Browser Automation (Playwright Chromium, headless): navigate, observe the page, click, fill, Tab, back |
| `tracker.py` | Journey Tracker: every agent action becomes an Agent Action (2.3) and a Journey Step (2.4) |
| `detector.py` | Journey Analyzer + Issue Detector: failed/repeated actions, incomplete goals, broken links, dead ends, accessibility and script problems, plus findings written by the LLM page review |
| `performance.py` | Performance Monitor -> Performance Metrics (2.6): page load, TTFB, FCP, success rate, requests, failed requests, size |
| `feedback.py` | Agent Feedback (2.7), written per agent with a recommendation (rewritten by the LLM when enabled) |
| `report.py` | Report Generator -> Testing Report (2.8) summary, including the LLM executive summary and priorities |
| `security.py`, `safety.py` | Safeguards (below) |

## How an LLM step works

1. The browser observes the page: links, buttons, inputs (each with a stable id), headings, alt-text gaps, unnamed
   controls, zoom setting, visible text.
2. The agent sends the persona, its objective, the visited pages, its last steps and that element list to the model.
3. The model answers one JSON action: `click`, `fill`, `scroll`, `back`, `goto` (same site only), `tab`, or `finish`.
4. `llm/decider.py` checks the proposal: the action must be known, the element id must exist on the page it was shown,
   risky controls (buy/pay/delete/logout/...) are refused, credential/payment fields are never filled, navigation must
   stay on the target host.
5. The browser executes it; the Journey Tracker records the action with the model's one-line reasoning
   (`Clicked "Pricing" — LLM: following the main navigation to cover pricing`).
6. If the model is unavailable (no key, quota, timeout, budget) that step falls back to the rule-based decision, and the
   run continues. A simulation never fails because of the LLM.

On top of the steps, per agent: one page-review call per new page (extra UX/accessibility findings), one issue-analysis
call that rewrites that agent's findings, one feedback call. Once per run: goal understanding, and the report writer.

## Agents in each mode

| Agent | LLM mode | Rule-based mode (no key) |
|---|---|---|
| Explorer | model picks each next page/control to cover the site | breadth-first crawl of same-site links, default 8 pages |
| GoalOriented | model pursues each testing goal and judges honestly whether it was reached | keyword/synonym match up to 2 steps from the start page |
| Frustrated | model behaves like an impatient visitor: retries dead controls, abandons confusing pages | fixed click hammering, empty-form check, mistyped URL |
| Accessibility | model chooses pages/keyboard checks and writes findings; keyboard walk and structure audit stay deterministic | keyboard walk, labels, alt text, heading order, zoom |

The Accessibility agent's measurements stay deterministic on purpose: a keyboard walk is a fact, and letting a model
guess it would make the report less trustworthy. The model adds judgement (link text, clarity, focus order).

## Custom personas

Every agent accepts two optional settings in the wizard (or in `agent_settings`): `persona_name` and
`persona_description`. They replace/augment the persona paragraph in the model prompt, so a test can run as e.g.
"Rushed parent, shopping with a toddler" instead of the default impatient visitor. Defaults:

* Explorer: curious, systematic first-time visitor.
* GoalOriented: task-driven visitor with one concrete goal.
* Frustrated: impatient visitor with very low tolerance.
* Accessibility: keyboard and screen-reader user.

## Configuration (environment variables, `ugentix-backend/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | – | Google Gemini key (from https://aistudio.google.com/apikey). Also accepted: `LLM_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY` |
| `LLM_MODE` | `auto` | `auto` = LLM when a key is present, else rule-based · `off` = always rule-based · `require` = fail the simulation if no model is configured |
| `LLM_PROVIDER` | detected | `gemini`, `openai`, `anthropic`, `openai_compatible`, `mock` |
| `LLM_MODEL` | `gemini-2.5-flash` | model that decides the agents' steps |
| `LLM_ANALYSIS_MODEL` | = `LLM_MODEL` | optional separate model for issue analysis and the report |
| `LLM_BASE_URL` | provider default | for OpenAI-compatible endpoints (OpenRouter, Groq, Ollama, LM Studio) |
| `LLM_TIMEOUT_SECONDS` | `45` | per-call timeout |
| `LLM_MAX_CALLS` | `150` | hard cap on model calls per simulation |
| `LLM_MAX_RETRIES` | `4` | retries per call on 429/5xx/network errors; a provider retryDelay hint (Gemini sends one on 429) is honored |
| `LLM_MIN_INTERVAL_SECONDS` | `0` | optional pacing between calls; ~13 keeps a Gemini free-tier key (5 requests/minute) fully LLM-driven at the cost of longer runs |
| `LLM_MAX_OUTPUT_TOKENS` | `800` | cap per reply |
| `LLM_TEMPERATURE` | `0.3` | sampling temperature |

The key is only read by the engine process and is never logged, returned by the API or written into a report. The
frontend asks `GET /api/engine/info` which reports the provider/model in use (never the key).

## Safeguards (defaults, unchanged from the rule-based build)

* **SSRF**: only `http/https`; targets that resolve to private, loopback, link-local (e.g. cloud metadata
  169.254.169.254), reserved or multicast addresses are refused. Enforced when the test is submitted (HTTP 422), at
  engine start, and **on every browser request** (redirects and sub-resources included). Hosts are re-resolved
  every 30 seconds so a DNS record rebound mid-run is blocked quickly; the residual window (an already-open
  connection) needs an egress-restricted runner for a hard guarantee - see DEPLOY.md.
* `ALLOW_PRIVATE_TARGETS=true` lifts the block. Use it only on a developer machine (for the sample site / your own app).
* **No credential entry**: password, payment-card, OTP and similar fields are never filled, in either mode. The LLM layer
  refuses them even if the model proposes them.
* **No risky actions**: buy, pay, order, checkout, delete, cancel, confirm, log out, unsubscribe, donate, transfer are not
  clicked or opened (`allow_risky_actions` setting overrides; word-based, so best-effort). The LLM layer refuses them too.
* **Forms are never submitted** unless `simulation_settings.submit_forms` is `true` (checkbox in the wizard, off by
  default). The model is told this and the decider does not need to enforce it: submission only happens in the code path
  guarded by that setting.
* **Model limits**: `LLM_MAX_CALLS` per simulation, one page review per page per agent, `LLM_MAX_OUTPUT_TOKENS` per reply.
* **Run limits**: max 20 pages per agent, 300 steps and 300 s per simulation (clamped to 1000 steps / 900 s), 250 ms pause
  between steps, max 5 active simulations per user; all numbers from the request are clamped.
* The simulator identifies itself as `UGENTIX-Simulator/1.0`. It does not read robots.txt: only test sites you own or may test.
* Not covered: authentication flows, file uploads, multi-tab/iframe handling, JavaScript-heavy canvas apps, rate limiting
  per target host across users, request queueing.

## Settings (all optional, `simulation_settings` / `agent_settings`)

`max_pages` (8), `step_delay_ms` (250), `submit_forms` (false), `max_steps` (300), `timeout_seconds` (300), `nav_timeout_ms`
(15000), `allow_risky_actions` (false), `max_tabs` (25, Accessibility), `max_retries` (3, Frustrated), `persona_name`,
`persona_description` (all agents).

## Run the tests

```bash
playwright install chromium
python -m pytest -q          # 58 tests: logic, LLM layer, engine vs. local sample site, full API chain
```

`tests/test_llm.py` covers the LLM layer with the **mock provider** (no network, no key): provider detection from env,
JSON parsing, call budget, network failure, the decider's safety refusals, custom personas, and two full runs (engine and
HTTP API -> backend -> engine -> Chromium -> report) with the LLM path enabled.

**What is not tested here:** a real model's answers. No API key is available in this environment, so the prompts have
not been run against Gemini 2.5 Flash. The wiring, contracts, safety checks and fallbacks are tested; the quality of the
model's decisions (which link it picks, whether its issue wording is good) needs one real run with a key.

`tests/sample_site.py` is a tiny website with deliberate defects (broken link, missing alt, unlabeled field, dead button,
JS error, page without links, risky links/buttons as bait).
