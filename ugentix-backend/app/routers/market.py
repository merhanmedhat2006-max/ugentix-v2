"""Market research API: the same pipeline the command line runs (Gemini grounding, then Tavily search).

Nothing here invents a source. A run with no search provider returns an explicit unavailable status and the reason,
and the screen shows that instead of a report.
"""
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..deps import current_user
from ..errors import ApiError
from ai_engine.market.client import MarketBrief, MarketIntelligence
from ai_engine.market.render import render_markdown
from ai_engine.market.types import SearchUnavailable

log = logging.getLogger("ugentix.market")
router = APIRouter(prefix="/api/market", tags=["market"])


class ResearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    product: str = Field(default="", max_length=120)
    max_sources: int = Field(default=6, ge=1, le=12)


def _sources(report) -> list[dict]:
    """The numbered source list the report ends with, as rows a screen can show with their tiers."""
    rows = []
    for source in getattr(report, "rendered_sources", []) or []:
        rows.append({
            "number": source.number, "url": source.url, "tier": source.tier,
            "tier_label": source.quality_words.split(":")[0] if source.quality_words else "",
            "retrieved_at": source.retrieved_at, "verified": source.verified, "inferred": source.inferred,
            "quality_note": source.quality_note, "line": source.line(),
        })
    return rows


@router.get("/capabilities")
def capabilities(user=Depends(current_user)):
    """Which provider does what, so the screen can say what a run will use before it starts."""
    report = MarketIntelligence().capabilities()
    return {"text": report.text_report(), "data": report.as_dict()}


@router.post("/research")
def research(body: ResearchRequest, user=Depends(current_user)):
    """Search, read the sources, and return the report with its numbered sources and source tiers."""
    client = MarketIntelligence()
    brief = MarketBrief(product=body.product.strip(), queries=[body.query.strip()], max_sources=body.max_sources)
    try:
        report = client.research(brief)
    except SearchUnavailable as exc:
        raise ApiError(503, "search_unavailable",
                       "No search provider is configured, so there is nothing to search. Add a Tavily key and try again.",
                       {"reason": str(exc)[:200]})
    except Exception as exc:  # a provider failure is reported, never replaced with an invented answer
        log.exception("market research failed")
        raise ApiError(502, "market_failed",
                       "The market search did not finish. The provider returned an error.",
                       {"reason": str(exc)[:200]})
    try:
        markdown = render_markdown(report)
    except Exception as exc:
        log.exception("market render failed")
        raise ApiError(502, "market_failed", "The report could not be written from the sources that were read.",
                       {"reason": str(exc)[:200]})
    return {
        "status": report.status,
        "generated_at": report.generated_at,
        "queries": report.queries,
        "markdown": markdown,
        "sources": _sources(report),
        "notes": report.notes,
        "verified_share": report.verified_share,
        "summary_lines": report.summary_lines(),
    }
