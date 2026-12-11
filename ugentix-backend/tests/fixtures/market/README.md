# Market test fixtures

Every file here says what it is. `recorded` means a verbatim capture of a public page or of a live
provider response, with the URL and capture time in the file itself (HTML) or in its `fixture` block
(JSON). `synthetic` means written by hand: fictional vendors on reserved `example.com`/`example.org`
hosts, shaped from a provider's documented schema. No synthetic file is presented as real market data,
and the tests assert the label.

No live provider API was called with a key: the success payloads are synthetic because no key was
available, and only the unauthenticated error responses are genuine captures.

| File | Kind | Source / basis | Captured | Purpose | sha256 |
| --- | --- | --- | --- | --- | --- |
| `recorded_brave_search_422_2026-12-11.json` | recorded | https://api.search.brave.com/res/v1/web/search | 2026-12-11T00:47Z | verbatim live response with no token: 422 validation mapping | `d893281b64f936be` |
| `recorded_example_com_2026-12-11.html` | recorded | https://example.com/ | 2026-12-11T00:52Z | a minimal real page: fetch and text extraction basics | `a9ff40a2bb322e31` |
| `recorded_example_com_robots_404_2026-12-11.html` | recorded | https://example.com/robots.txt | 2026-12-11T00:47Z | a real 404 response for robots.txt (HTML body): 404 must mean "no rules" | `25ddf2c883e0d195` |
| `recorded_python_org_robots_2026-12-11.txt` | recorded | https://www.python.org/robots.txt | 2026-12-11T00:47Z | a real robots.txt with crawler-specific rules | `18cb4cd525df8528` |
| `recorded_serper_search_403_2026-12-11.json` | recorded | https://google.serper.dev/search | 2026-12-11T00:47Z | verbatim live response with no key: 403 auth mapping | `5df2807bae87d60e` |
| `recorded_tavily_pricing_2026-12-11.html` | recorded | https://www.tavily.com/pricing | 2026-12-11T00:52Z | a real pricing page: claim extraction, plan prices ($0.008/credit, $30 Project), competitor name from meta tags, nav "Log in" link that must not count as a wall | `6bac89b34ebe01d6` |
| `recorded_tavily_robots_2026-12-11.txt` | recorded | https://www.tavily.com/robots.txt | 2026-12-11T00:47Z | a real robots.txt that allows the agent | `56389683ed076272` |
| `recorded_tavily_search_401_2026-12-11.json` | recorded | https://api.tavily.com/search | 2026-12-11T00:47Z | verbatim live response with no key: 401 auth mapping | `b4dd0805e1ecca41` |
| `synthetic_article.html` | synthetic | written for the tests; vendors are fictional | 2026-12-11 | prose claims plus navigation and cookie boilerplate that must be filtered out | `0c2e5814bc707f9a` |
| `synthetic_brave_search_response.json` | synthetic | shape from https://api-dashboard.search.brave.com/app/documentation/web-search/responses | 2026-12-11 | successful search shape: web.results parsing | `36c3785dc6751eb5` |
| `synthetic_js_shell.html` | synthetic | written for the tests | 2026-12-11 | an empty app shell: js_required, or a Playwright render when available | `ed66527e8639e4eb` |
| `synthetic_login_wall.html` | synthetic | written for the tests; vendors are fictional (northwind.example.org) | 2026-12-11 | password form + sign-in cue: the fetcher must refuse and return no text | `c1c7e72879f76d9a` |
| `synthetic_pricing_page.html` | synthetic | written for the tests; vendors are fictional (zephyr.example.com) | 2026-12-11 | plan prices, JSON-LD Offer, feature list, nav "Log in" link, and an embedded instruction-like sentence that must be detected and never become a claim | `161ee7d49a9d3dfa` |
| `synthetic_serper_search_response.json` | synthetic | shape from https://serper.dev/playground | 2026-12-11 | successful search shape: organic[] parsing | `7308fca2b463061b` |
| `synthetic_tavily_search_response.json` | synthetic | shape from https://docs.tavily.com/documentation/api-reference/endpoint/search | 2026-12-11 | successful search shape: request/parse tests | `58143151afd7f3d8` |

## Re-recording a captured fixture

```bash
UA='UGENTIX-market/0.1 (+https://github.com/merhanmedhat2006-max/Ugentix-)'
curl -sS -A "$UA" https://www.tavily.com/pricing -o recorded_tavily_pricing_<date>.html
curl -sS -A "$UA" -X POST https://api.tavily.com/search -H 'Content-Type: application/json' \
     -d '{"query":"project management software pricing","max_results":2}' -o recorded_tavily_search_401_<date>.json
```

Keep the new capture's label line (HTML) or `fixture.kind` (JSON) accurate, and update this table.
