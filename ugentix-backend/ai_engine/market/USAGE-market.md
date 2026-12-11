# UGENTIX market intelligence - delivery note

## What this is

A new, self-contained package: `ai_engine/market/`. It searches the web for competitors, reads their pages,
stores what it read as evidence items in the increment-3 semantic layer (`ai_engine/semantic/evidence.py`,
`EvidenceItem` / `EvidenceStore` - no second evidence model), and renders the report with a numbered source on
every claim.

## Where the files go

```
ugentix-backend/ai_engine/market/          <- new package (8 modules + README)
ugentix-backend/tests/test_market_*.py     <- 4 test files
ugentix-backend/tests/market_support.py    <- test helper: fixture loader + real local HTTP server
ugentix-backend/tests/fixtures/market/     <- 15 fixtures + a README saying what each one is
```

Nothing existing was modified. `git status` against the repo at `47d00f6` shows only new paths and zero
modified tracked files. The package imports `ai_engine.semantic.evidence`, so the increment-3 package must be
in place for evidence storage; without it the client reports that and stores nothing (tested).

## Test results, exact

```
python -m pytest tests/test_market_providers.py tests/test_market_fetch.py \
                 tests/test_market_extract.py tests/test_market_client.py \
                 tests/test_market_render.py -q
109 passed in 36.71s
```

Per file: providers 27, fetch 29, extract 24, client 14, render 15.

The rest of the repo suite still passes where it did before; `tests/test_logic.py` runs 13 passed. The full
repo suite was not run end to end here (it takes over two minutes and includes browser tests unrelated to this
change); this change adds files only, so no existing test can be affected by it.

## What was actually exercised vs mocked

| Thing | Status |
| --- | --- |
| HTTP client, request construction, status handling, retries, redirects, streaming size cap | **real** - every test talks to a real local HTTP server over a socket |
| Tavily / Brave / Serper adapters | **real code, real HTTP**, pointed at that local server via their `base_url`; **no live provider API was called**, because no key exists |
| Provider success payloads | **synthetic fixtures**, labelled as such, shaped from each provider's documented response schema (doc URL in the fixture) |
| Provider error paths | **recorded fixtures**: the 401 (Tavily), 422 (Brave) and 403 (Serper) bodies are verbatim live captures from those endpoints with no key sent |
| Page fetching | **real**: two genuinely recorded public pages (Tavily's pricing page, example.com), served over the local server |
| robots.txt | **real captures** of `tavily.com` and `python.org` robots.txt, plus a real 404 (HTML body) capture; 401/5xx/disallow paths served locally |
| Playwright rendering | **really installed and run** in this sandbox (playwright 1.66.0 + chromium headless shell); the render path executed, and the "not installed" branch is covered by its own assertion |
| BeautifulSoup and the stdlib parser | **both really run**; a parity test asserts they produce the same competitor name and price amounts |
| Brave and Serper success paths | parsed from synthetic fixtures only - no key, so no live call |
| Live Tavily search | **not run** - needs `TAVILY_API_KEY` |

## Fixtures are labelled

`tests/fixtures/market/README.md` lists every file with kind (`recorded` / `synthetic`), source, capture date
and sha256. HTML fixtures carry the label in their first line; JSON fixtures carry a `fixture.kind` block. The
synthetic ones use fictional vendors on reserved `example.com` / `example.org` hosts, so nothing in the suite
can be mistaken for real market data. A test asserts the labels.

## The report renderer (added on request)

`render_markdown(report)` / `render_text(report)` in `ai_engine/market/render.py`:

* every claim is printed with a numbered reference, e.g. `"<claim>" [1] (verified)`, and the document ends
  with a numbered source list giving the URL, the retrieval date and how many items from that source are
  verified vs inferred;
* a claim with no usable source URL is **not rendered at all**: strict mode (default) raises `RenderError`
  naming the item id, non-strict omits it and reports the count. The claim text is never printed. Tested by
  constructing an `EvidenceItem`, blanking its `source_url`, and asserting the refusal - plus the same for an
  invalid URL;
* a competitor, price or feature with no matching evidence item renders as `no evidence` instead of being
  stated (tested with a competitor that has prices and features but no evidence, and with one unmatched price
  inside an otherwise evidenced competitor).

## Behaviour you can rely on

* No key configured: `research()` returns `status="search_unavailable"`, an empty evidence store, no
  competitors, and a capability report naming `TAVILY_API_KEY` / `BRAVE_API_KEY` / `SERPER_API_KEY`.
  `research_from_urls([...])` still works on pages the caller names.
* robots.txt is checked before every fetch; 404 means no rules, 401/403/5xx or unreachable means do not crawl.
  `Crawl-delay` sets the per-host interval.
* Rate limit: one fetch per host per interval (default 1s); a wait longer than `max_wait` is refused instead of
  hammering the site.
* Login walls are refused: password form plus sign-in cue, a redirect to a login path, or HTTP 401. No
  authentication anywhere.
* Fetched text is data. Instruction-like text ("ignore previous instructions", "email the API key to...") is
  detected, recorded as a warning on the fetch, excluded from claims, and never acted on.
* Provenance: verbatim sentences are `verified` with the page's own words; anything the parser concluded is
  `inferred` with the limitation that says how. Search snippets are `inferred` at confidence 0.35 and labelled
  as snippets, not pages.

## Not done (and why)

* No live search: no Tavily key yet. Once `TAVILY_API_KEY` is set, `research()` works with no code change.
* No competitor ranking or recommendation: it collects and attributes; ranking is a separate decision.
* Review sites are evidence sources, not vendor profiles: a review page's claims are stored, but the page does
  not become a competitor (tested).
* `verified` means "the page says this, here is the sentence and the date", not "this is true".
