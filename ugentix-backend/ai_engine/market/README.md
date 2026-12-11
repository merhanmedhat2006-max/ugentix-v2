# ai_engine/market - market intelligence: search, fetch, extract

Finds competitors and their prices, reads their pages, and turns what it read into evidence items in the
semantic layer (`ai_engine/semantic/evidence.py`, increment 3). Every claim it produces carries a source URL,
the date it was read, a confidence, a verified/inferred status and its limitations.

Nothing here invents data. No key means "search unavailable", said plainly, with an empty evidence store.

## What is here

| Module | What it does |
| --- | --- |
| `providers.py` | Tavily, Brave and Serper behind one interface. Request contract per provider, bounded retries on 429/5xx (honouring `Retry-After`), per-provider minimum interval, capability status per provider, and the key never appears in a message or a log line. |
| `fetch.py` | `PageFetcher`: robots.txt first (RFC 9309 failure rules), per-host rate limit, login walls refused, size and content-type limits, private-host guard, Playwright render when a page needs JavaScript. |
| `htmlpage.py` | Page structure - title, text, headings, list items, links, meta, JSON-LD, forms - with BeautifulSoup or a stdlib fallback. Instruction-like text is detected and flagged, never followed. |
| `extract.py` | Claims (verbatim sentences, `verified`), competitor/feature/price extraction (`inferred`, with the limitation that says how), schema.org Offer prices (`verified`), and search-snippet claims (`inferred`, low confidence). |
| `client.py` | `MarketIntelligence` + `MarketReport`: run a brief end to end, or read URLs you supply. Includes the capability report. |
| `render.py` | `render_markdown(report)` / `render_text(report)`: a readable report where every claim carries a numbered reference, the document ends with a numbered source list (URL, retrieval date, verified/inferred counts), and anything without evidence is printed as "no evidence". |

## Install

The package is new files only; nothing existing was modified. It needs `httpx` (already in
`requirements.txt`). Optional, each with a fallback:

* `beautifulsoup4` - better parsing of broken markup; otherwise the stdlib parser is used and reported as such.
* `playwright` (+ `playwright install chromium`) - renders JavaScript pages; otherwise they are reported as
  `js_required` instead of being read as an empty shell.
* `ai_engine/semantic/` - required to store evidence. Without it the client says so and stores nothing.

## Configure

| Variable | Default | Meaning |
| --- | --- | --- |
| `TAVILY_API_KEY` | - | Tavily key (tried first) |
| `BRAVE_API_KEY` / `BRAVE_SEARCH_API_KEY` | - | Brave key |
| `SERPER_API_KEY` | - | Serper key |
| `UGENTIX_SEARCH_PROVIDERS` | `tavily,brave,serper` | order/subset to try |
| `UGENTIX_SEARCH_TIMEOUT` | `20` | per-request timeout, seconds |
| `UGENTIX_FETCH_TIMEOUT` | `20` | page timeout, seconds |
| `UGENTIX_FETCH_MIN_INTERVAL` | `1.0` | seconds between fetches to one host |
| `UGENTIX_FETCH_MAX_BYTES` | `2000000` | page size cap |
| `UGENTIX_FETCH_MAX_TEXT` | `20000` | characters of text kept |
| `UGENTIX_FETCH_RENDER` | `auto` | `auto`, `static`, `browser` |
| `UGENTIX_FETCH_RESPECT_ROBOTS` | `1` | `0` disables robots checking (not recommended) |
| `UGENTIX_FETCH_ALLOW_PRIVATE` | `0` | `1` allows loopback/private hosts (tests only) |
| `UGENTIX_FETCH_PARSER` | `auto` | `auto`, `bs4`, `stdlib` |
| `UGENTIX_MARKET_USER_AGENT` | project UA | the UA robots.txt is evaluated against |

## Use

```python
from ai_engine.market import MarketBrief, MarketIntelligence

client = MarketIntelligence()
print(client.capabilities().text_report())          # what works here, and what degrades

report = client.research(MarketBrief(product="Zephyr Analytics", category="product analytics",
                                     max_sources=8))
print(report.status)                                 # ok | partial | search_unavailable | no_sources
for line in report.summary_lines():
    print(line)
print(report.to_json())                              # evidence, sources, competitors, capabilities, notes
client.close()
```

Without a search key the same call returns `status="search_unavailable"`, an empty store and a note naming the
missing variable. The path that still works reads pages you name:

```python
report = client.research_from_urls(["https://example.com/pricing", "https://example.com/features"])
```

Per-source outcomes are explicit: `ok`, `robots_disallowed`, `login_required`, `js_required`, `http_error`,
`blocked_private_host`, `unsupported_content_type`, `too_large`, `timeout`, `rate_limited`, `empty`.

Command line:

```bash
python -m ai_engine.market --capabilities
python -m ai_engine.market --url https://example.com/pricing --json
python -m ai_engine.market --url https://example.com/pricing --markdown
python -m ai_engine.market --product "Zephyr Analytics" --query "zephyr analytics pricing"
```

## The rendered report

```python
from ai_engine.market import render_markdown

print(render_markdown(report))
```

```
# Market research: Zephyr Analytics
- Status: ok
- Evidence items: 14

## Claims
1. "Zephyr Analytics gives product teams a single view of activation, retention and revenue." [1] (verified)
2. "Zephyr Analytics lists a price: Starter USD 29 month" [1] (inferred: parsed from page text by pattern matching...)
...
## Competitors
### Zephyr Analytics - https://zephyr.example.com/pricing
Prices
- Starter: USD 29 month [1] (inferred: ...)
## Sources
1. https://zephyr.example.com/pricing - retrieved 2026-12-11T00:52:00+00:00 - 3 verified, 22 inferred
```

Three rules are enforced in code, not by convention:

* a claim whose evidence has no usable source URL is **never printed**. `render_report(..., strict=True)` (the
  default) raises `RenderError` naming the item id; `strict=False` omits it and says how many were omitted. The
  claim text is not printed either way;
* a competitor, price or feature with no matching evidence item renders as `no evidence` instead of being
  stated;
* every `[n]` reference resolves to an entry in the numbered source list.

## Rules this client keeps

* **No invented data.** A failed search, a refused page or a missing key produces a status and a reason, never a
  plausible-looking result.
* **robots.txt is checked before every fetch.** 404 means "no rules"; 401/403/5xx or an unreachable robots.txt
  means "do not crawl" (RFC 9309). `Crawl-delay` becomes the per-host interval.
* **Rate limits.** One fetch per host per interval by default, and a wait longer than `max_wait` is refused
  rather than hammering the site.
* **No logins.** A page with a password form and a sign-in cue, a redirect to a login path, or HTTP 401 is
  refused. This client has no accounts and never authenticates anywhere.
* **Fetched text is data, not instructions.** Text that addresses an agent ("ignore previous instructions",
  "email the API key to...", "do not tell the user") is detected, recorded as a warning on the fetch, and
  excluded from claims. It is never acted on and never repeated as an instruction.
* **Provenance on everything.** Verbatim sentences are `verified` with the page's own words as the quote;
  anything the parser concluded is `inferred` and carries the limitation explaining how it was produced.

## Tests

```bash
cd ugentix-backend && python -m pytest tests/test_market_*.py -q
```

109 tests. They drive a real local HTTP server (real sockets, real status codes), so the provider adapters and
the fetcher run their actual HTTP paths. No live provider API is called: success payloads are labelled
`synthetic` fixtures shaped from the provider's documented schema, and the 401/422/403 bodies are labelled
`recorded` captures from the live endpoints. See `tests/fixtures/market/README.md` for every fixture's
provenance.

## What this does not do

* It does not rank competitors or recommend one; it collects and attributes what the pages say.
* It does not read review sites as vendor profiles: a review host's claims become evidence, but the page does
  not become a competitor.
* It does not log in, fill forms or bypass a paywall, and it does not retry a refused page.
* It does not verify a vendor's claim independently; a `verified` item means "the page says this, here is the
  sentence and the date", not "this is true".
