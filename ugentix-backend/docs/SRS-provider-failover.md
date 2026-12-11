# SRS: automatic multi-provider LLM failover in UGENTIX

Status: implemented. This document is the specification the code is written against, and it names where each
requirement lives. It is not a plan: every item below exists in the repository, and the two live-only items say so.

## 1. Purpose and scope

UGENTIX drives browser agents, a cognitive layer, a market-intelligence client and a dashboard with a large
language model. One provider is not enough: free-tier quotas run out mid-run, keys get rate limited, endpoints
have bad minutes. Today a single provider failure ends the run or, worse, leaves it half done.

This specification covers:

- one provider manager that every model call in the system goes through;
- Gemini as the preferred provider and Groq as the automatic fallback;
- bounded retries with backoff, a circuit breaker with cooldowns, automatic recovery, and no flapping;
- state preservation across a switch, with resume from the last safe checkpoint;
- one provider-neutral interface for text, structured JSON, vision, tool calling, streaming, token usage,
  normalized errors and capability detection;
- market intelligence through Gemini's search grounding, with Tavily as the optional independent provider;
- a strict real-data policy: no mock provider, no fabricated answer, no demo path reachable from production;
- monitoring endpoints and a dashboard page;
- validation: unit tests with controlled failure injection, plus live integration tests that skip without keys.

Out of scope: multi-tenant key management, provider billing, and any form of model training.

## 2. Definitions

| Term | Meaning |
| --- | --- |
| provider | One model API: Gemini, Groq, or an OpenAI-compatible/Anthropic endpoint |
| primary | The preferred provider (`UGENTIX_LLM_PRIMARY`, default `gemini`) |
| fallback | The provider used when the primary cannot answer (`UGENTIX_LLM_FALLBACK`, default `groq`) |
| logical call | One request the caller makes, however many provider attempts it takes |
| rate limit | A temporary refusal that clears on its own (HTTP 429 with a per-minute style reason) |
| exhausted quota | A refusal that will not clear by waiting (the project's quota is spent) |
| breaker | Per-provider state that stops calling a provider after repeated failures |
| cooldown | How long a provider is parked before it is tried again |
| flap | Repeated switching back and forth inside a short window |
| checkpoint | One durable JSON document holding everything a run needs to resume |
| capability | A feature a provider supports: text, structured JSON, vision, tool calling, streaming, search |

## 3. Functional requirements

### FR-1 One manager for every call

All model calls go through `ai_engine/llm/manager.py::ProviderManager`: the browser agents, the cognitive layer
(`ai_engine/llm/analysis.py`, `decider.py`), the market client and the backend dashboard. `LLMClient`
(`ai_engine/llm/client.py`) is the only object the rest of the system sees; it owns a manager and routes every
`complete`, `complete_json`, `vision`, `tool_call`, `stream` and `search` through it.

### FR-2 Gemini first, Groq automatically

The manager orders providers primary, then fallback, then anything else configured. A provider that is cooling
down, has an open breaker or is not configured is skipped. A call is replayed unchanged to the next provider, and
the response records which provider and model actually answered.

### FR-3 Rate limit and exhausted quota are different

`ai_engine/llm/errors.py::classify_response` separates them. A temporary rate limit pauses the provider for the
provider's own `Retry-After` when it sent one, otherwise for `UGENTIX_LLM_COOLDOWN_RATE_LIMIT_SECONDS`, and the
fallback serves the call meanwhile. An exhausted quota parks the provider for
`UGENTIX_LLM_COOLDOWN_QUOTA_SECONDS` and is never retried on the same provider inside the same call.

### FR-4 Bounded retries, backoff, no infinite loop

Per logical call: at most `UGENTIX_LLM_MAX_PROVIDER_ATTEMPTS` provider attempts, at most
`UGENTIX_LLM_MAX_RETRIES_PER_PROVIDER` retries on one provider, and at most
`UGENTIX_LLM_MAX_WAIT_SECONDS` of sleeping in total. Backoff is exponential between
`UGENTIX_LLM_BACKOFF_BASE_SECONDS` and `UGENTIX_LLM_BACKOFF_MAX_SECONDS`. When the budget is spent the manager
stops and raises; it never loops.

### FR-5 Circuit breaker, cooldowns, recovery, flap guard

`ProviderHealth` (in `manager.py`) tracks state, consecutive failures, cooldown deadline, breaker opens, calls,
successes, failures, rate-limit and quota hits, and the last error. The breaker opens after
`UGENTIX_LLM_BREAKER_THRESHOLD` consecutive failures and its cooldown doubles per consecutive failure, capped at
one hour. When a cooldown expires the provider is tried again; one success clears the failures and makes it the
preferred provider again, and the recovery is recorded. More than `UGENTIX_LLM_MAX_SWITCHES` switches inside
`UGENTIX_LLM_FLAP_WINDOW_SECONDS` parks the failing provider for the whole window instead of bouncing per call.

### FR-6 State preservation and resume

`ai_engine/checkpoint.py` holds the run: plan, completed agents, agent memory, persona state, bounded
conversation, browser page and storage-state path, behaviour graph, knowledge graph, evidence, market results,
completed steps and provider state. Writes are atomic (temp file plus `os.replace`). `ai_engine/engine.py`
saves a checkpoint after every agent and resumes from it: completed agents are not re-run, the browser context is
rebuilt from the saved storage state and URL, and the provider snapshot explains why the active provider changed.
A checkpoint that is unreadable, from a newer version or for a different target is ignored rather than guessed at.

### FR-7 One provider interface

`ai_engine/llm/providers/base.py` defines `ModelRequest`, `ModelResponse`, `Usage` and `BaseProvider`. Every
adapter implements `_complete` and, where supported, `stream` and `search`. Model ids come from configuration
(`LLM_MODEL`, `GEMINI_MODEL`, `GROQ_MODEL`), never from a constant table inside the adapters.

### FR-8 Capability detection

`ai_engine/llm/capabilities.py` declares what each adapter supports. `BaseProvider.complete` refuses a request
the provider cannot serve before anything is sent, and the manager treats that refusal like any other failure: it
switches to a provider that has the capability. Groq's real capabilities are text, structured JSON, tool calling
and streaming, with vision only on vision models (`GROQ_VISION`, or the model-id hints in
`ai_engine/llm/providers/groq.py`). Groq has no web search and its `search()` refuses with a capability error.

### FR-9 Market intelligence

`ai_engine/market/providers.py::GeminiGroundingProvider` is the primary search source: it calls Gemini with
`google_search` grounding through the same adapter the agents use, and maps the grounded citations to results with
their URLs, snippets and retrieval times. Tavily, Brave and Serper follow as independent search APIs, which is the
whole answer when Gemini is rate limited or down. Groq is deliberately absent from the search order, because it
has no built-in web search and must never be presented as if it did.

### FR-10 Strict real data

No mock provider ships and none can be selected. `ai_engine/policy.py` enforces the endpoint rule (in strict mode a
local or private endpoint is refused). When no provider can serve a call the manager raises
`ProviderError(kind="no_provider")` with every provider's state; the engine then stops with its state saved and the
run is reported as incomplete. Nothing in the product fabricates an answer, a page or a result. Test determinism
comes from doubles under `tests/_doubles/` wired by monkeypatch, which are unreachable from configuration, the
environment or runtime code.

### FR-11 Monitoring

`GET /api/engine/info` reports the engine mode and the failover configuration. `GET /api/engine/providers` reports
live provider state, cooldowns, breaker counts, switches, recoveries, retries, exhausted calls, events, settings,
token usage and cost. `POST /api/engine/providers/reset` closes every circuit and clears the event log. No endpoint
ever returns a key: `ProviderConfig.as_dict()` and `ProviderStatus` expose only whether one is present.

### FR-12 Validation

`tests/test_failover.py` injects every failure the specification names: rate limit, exhausted quota, auth
rejection, server errors, a dead primary, breaker open and recovery, flap guard, wait budget, capability gaps,
schema violations, streaming failures before and after the first token, and the no-provider case.
`tests/test_checkpoint.py` covers the state document and the store. `tests/test_live_providers.py` runs against the
real APIs and skips when the keys or `GROQ_MODEL` are absent; it records the provider, model id, latency and token
usage of what actually answered.

## 4. Diagrams

### 4.1 Architecture

```mermaid
flowchart TD
    subgraph callers[Callers]
        AG[Browser agents]
        CO[Cognitive layer]
        MK[Market client]
        BE[Backend dashboard]
    end
    AG --> LC[LLMClient]
    CO --> LC
    MK --> LC
    BE --> SNAP[manager.snapshot]
    LC --> PM[ProviderManager]
    PM --> POL[DataPolicy]
    PM --> REG[HealthRegistry: health, breaker, cost, events]
    PM --> CP[Capability checks]
    PM --> G[Gemini adapter]
    PM --> Q[Groq adapter]
    PM --> O[OpenAI / Anthropic adapters]
    G --> GAPI[(generativelanguage.googleapis.com)]
    Q --> QAPI[(api.groq.com/openai/v1)]
    MK --> SR[SearchRouter]
    SR --> GG[Gemini grounding]
    SR --> TV[Tavily / Brave / Serper]
    PM --> CK[Checkpoint store]
    CK --> FS[(JSON per run + storage state)]
```

### 4.2 One logical call

```mermaid
flowchart TD
    A[Caller asks for text, JSON, vision, tool call, stream or search] --> B{Provider order}
    B --> C[Primary: Gemini]
    C -->|success| Z[Return response: provider, model, usage, citations]
    C -->|rate limit| D[Pause: Retry-After or cooldown]
    C -->|quota exhausted| E[Park: quota cooldown, no retry here]
    C -->|auth, server, network, capability| F[Record failure, maybe open breaker]
    D --> G{Attempts and wait budget left?}
    E --> H[Next provider]
    F --> G
    G -->|yes| C
    G -->|no| H
    H --> I[Fallback: Groq]
    I -->|success| Z
    I -->|failure| J{Any provider left?}
    J -->|yes| H
    J -->|no| K[Raise no_provider or exhausted error; state is saved]
```

### 4.3 Provider state machine

```mermaid
stateDiagram-v2
    [*] --> available
    available --> rate_limited: 429 temporary
    available --> quota_exhausted: quota spent
    available --> auth_failed: key rejected
    available --> circuit_open: threshold consecutive failures
    rate_limited --> available: cooldown expires and a call succeeds
    quota_exhausted --> available: cooldown expires and a call succeeds
    auth_failed --> available: cooldown expires and a call succeeds
    circuit_open --> available: cooldown expires and a call succeeds
    circuit_open --> circuit_open: fails again, cooldown doubles
    available --> circuit_open: flap guard trips
```

### 4.4 Switch and resume

```mermaid
sequenceDiagram
    participant E as Engine
    participant C as Checkpoint store
    participant M as ProviderManager
    participant G as Gemini
    participant Q as Groq
    E->>M: complete(request)
    M->>G: request
    G-->>M: 429 / quota / 5xx
    M->>M: classify, record health, switch
    M->>Q: same request, same fingerprint
    Q-->>M: response
    M-->>E: response from groq
    E->>C: save checkpoint (agents done, browser, graphs, provider)
    Note over E,C: process stops, or the run is resumed later
    E->>C: load checkpoint for this target
    C-->>E: plan, completed agents, browser storage state
    E->>E: skip completed agents, restore the page
    E->>M: next call, Gemini first again if its cooldown is over
```

## 5. Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` / `GOOGLE_API_KEY` | Gemini key | unset |
| `GEMINI_MODEL` | Gemini model id | `gemini-2.5-flash` |
| `GROQ_API_KEY` | Groq key | unset |
| `GROQ_MODEL` | Groq model id (required for Groq to be usable) | unset |
| `GROQ_VISION` | force vision capability for the Groq model | derived from the model id |
| `UGENTIX_LLM_PRIMARY` / `UGENTIX_LLM_FALLBACK` | provider order | `gemini` / `groq` |
| `UGENTIX_LLM_FAILOVER` | enable automatic failover | `1` |
| `UGENTIX_LLM_MAX_PROVIDER_ATTEMPTS` | provider attempts per call | `3` |
| `UGENTIX_LLM_MAX_RETRIES_PER_PROVIDER` | retries on one provider | `2` |
| `UGENTIX_LLM_BREAKER_THRESHOLD` | failures before the breaker opens | `3` |
| `UGENTIX_LLM_COOLDOWN_RATE_LIMIT_SECONDS` | pause after a rate limit | `60` |
| `UGENTIX_LLM_COOLDOWN_QUOTA_SECONDS` | park after an exhausted quota | `900` |
| `UGENTIX_LLM_COOLDOWN_SERVER_SECONDS` | first cooldown after server errors | `120` |
| `UGENTIX_LLM_COOLDOWN_AUTH_SECONDS` | park after a rejected key | `900` |
| `UGENTIX_LLM_BACKOFF_BASE_SECONDS` / `_MAX_SECONDS` | backoff bounds | `1` / `20` |
| `UGENTIX_LLM_MAX_WAIT_SECONDS` | sleeping budget per call | `30` |
| `UGENTIX_LLM_FLAP_WINDOW_SECONDS` / `UGENTIX_LLM_MAX_SWITCHES` | flap guard | `300` / `6` |
| `GEMINI_PRICE_INPUT_PER_MTOK` etc. | cost per million tokens | unset (cost reported as unknown) |
| `UGENTIX_CHECKPOINT_DIR` | where run checkpoints live | `.ugentix-checkpoints` |
| `UGENTIX_SEARCH_PROVIDERS` | search order override | `gemini,tavily,brave,serper` |
| `UGENTIX_STRICT_REAL_DATA` | refuse local/private endpoints | `0` |

## 6. Non-functional requirements

- **No secret leaves the process.** Keys are never logged, never in a message, never in an error string (adapters
  redact a key that a provider echoes back), never in a snapshot or a checkpoint.
- **Bounded everything.** Attempts, retries, sleeps and cooldowns all have ceilings, so one dead provider cannot
  hold a run.
- **Deterministic tests.** Time and sleeping are injected into the manager, so cooldowns and backoff are tested
  without waiting.
- **No invented data.** A missing capability, an empty result set and an unreachable provider are reported as what
  they are.

## 7. Acceptance criteria and status

| # | Criterion | Status |
| --- | --- | --- |
| AC-1 | Every model call goes through the manager | met |
| AC-2 | Gemini is preferred and Groq takes over automatically | met in code and in failure-injection tests; the live Groq call is pending the vault approval for the key and `GROQ_MODEL` |
| AC-3 | Rate limit and exhausted quota behave differently | met, including a real `quota_exhausted` classification from Google's own error |
| AC-4 | Retries, backoff and wait budget are bounded | met |
| AC-5 | Breaker opens, cooldown doubles, one success restores | met |
| AC-6 | Flap guard parks a provider that keeps switching | met |
| AC-7 | State survives a switch and a resume skips completed agents | met |
| AC-8 | Capabilities are checked before a request is sent | met; Groq is not claimed to search the web |
| AC-9 | Market search uses Gemini grounding first, then an independent API | met in code; the live grounding call on the current key returned Google's quota error, so the fallback path is what would serve today |
| AC-10 | No mock provider or demo path is reachable from production | met: the mock provider, the demo engine and the frontend demo data are deleted |
| AC-11 | Monitoring endpoints exist and never expose a key | met |
| AC-12 | Live tests run against the real APIs | Gemini text and structured output verified live; grounded search verified as a real quota failure; Groq and the failover/recovery run pending the approval |

## 8. Known limitations

1. The Gemini grounding call on the current free-tier key returns `quota_exhausted`. Grounded search needs quota
   the key does not have; the market path therefore depends on an independent search key (Tavily) until that
   changes.
2. A stream that fails after the first token is not replayed: the manager raises instead, because replaying would
   duplicate text the caller already received.
3. Cooldowns are per process. A restart forgets them; the checkpoint remembers which provider was active, not how
   long a cooldown had left.
4. Cost is only reported when prices are configured; nothing guesses a price.
5. The browser session survives a switch through the saved storage state, not through a live page. Cookies,
   localStorage and the URL come back; an in-flight form submission does not.
