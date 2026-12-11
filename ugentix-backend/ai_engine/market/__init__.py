"""UGENTIX market intelligence: search, fetch, extract - with provenance on everything and no invented data.

Public surface:

* ``providers``  - Tavily, Brave and Serper behind one interface, with capability status and no key leakage
* ``fetch``      - robots.txt, per-host rate limits, login walls refused, Playwright when a page needs JS
* ``htmlpage``   - page structure with instruction-like text detected and never followed
* ``extract``    - claims, competitors, features and prices as ``EvidenceItem``s in the semantic evidence layer
* ``client``     - ``MarketIntelligence`` and ``MarketReport``: the whole path, plus an honest capability report
"""
from .types import (  # noqa: F401
    OK,
    PARTIAL,
    SEARCH_UNAVAILABLE,
    NO_SOURCES,
    ERROR,
    REFUSALS,
    FetchRefused,
    FetchResult,
    MarketError,
    ProviderError,
    ProviderStatus,
    SearchResponse,
    SearchResult,
    SearchUnavailable,
    domain_of,
    normalize_url,
    utc_now_iso,
)
from .providers import (  # noqa: F401
    PROVIDER_CLASSES,
    BraveProvider,
    SearchProvider,
    SearchRouter,
    SerperProvider,
    TavilyProvider,
    build_provider,
    build_providers,
    provider_order,
)
from .fetch import (  # noqa: F401
    DEFAULT_USER_AGENT,
    FetchPolicy,
    PageFetcher,
    RateLimiter,
    RobotsCache,
    RobotsRules,
    detect_js_required,
    detect_login_wall,
    playwright_available,
)
from .htmlpage import (  # noqa: F401
    HtmlPage,
    beautifulsoup_available,
    find_price_mentions,
    looks_like_instruction,
    parse_html,
    scan_for_instructions,
)
from .extract import (  # noqa: F401
    ClaimExtractor,
    Competitor,
    CompetitorExtractor,
    PricePoint,
    make_item,
    new_store,
    parse_prices,
)
from .render import (  # noqa: F401
    MARKDOWN,
    NO_EVIDENCE,
    TEXT,
    RenderError,
    RenderResult,
    RenderedSource,
    render_markdown,
    render_report,
    render_text,
)
from .client import (  # noqa: F401
    AVAILABLE,
    DEGRADED,
    MISSING,
    CapabilityEntry,
    MarketBrief,
    MarketCapabilities,
    MarketIntelligence,
    MarketReport,
    SourceOutcome,
)

__all__ = [
    "OK", "PARTIAL", "SEARCH_UNAVAILABLE", "NO_SOURCES", "ERROR", "REFUSALS",
    "FetchRefused", "FetchResult", "MarketError", "ProviderError", "ProviderStatus", "SearchResponse",
    "SearchResult", "SearchUnavailable", "domain_of", "normalize_url", "utc_now_iso",
    "PROVIDER_CLASSES", "BraveProvider", "SearchProvider", "SearchRouter", "SerperProvider", "TavilyProvider",
    "build_provider", "build_providers", "provider_order",
    "DEFAULT_USER_AGENT", "FetchPolicy", "PageFetcher", "RateLimiter", "RobotsCache", "RobotsRules",
    "detect_js_required", "detect_login_wall", "playwright_available",
    "HtmlPage", "beautifulsoup_available", "find_price_mentions", "looks_like_instruction", "parse_html",
    "scan_for_instructions",
    "ClaimExtractor", "Competitor", "CompetitorExtractor", "PricePoint", "make_item", "new_store", "parse_prices",
    "AVAILABLE", "DEGRADED", "MISSING", "CapabilityEntry", "MarketBrief", "MarketCapabilities",
    "MarketIntelligence", "MarketReport", "SourceOutcome",
    "MARKDOWN", "TEXT", "NO_EVIDENCE", "RenderError", "RenderResult", "RenderedSource",
    "render_markdown", "render_report", "render_text",
]
