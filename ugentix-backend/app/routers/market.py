"""Market research API: the same pipeline the command line runs (Gemini grounding, then Tavily search).

Nothing here invents a source. A run with no search provider returns an explicit unavailable status and the reason,
and the screen shows that instead of a report.
"""
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..deps import current_user
from ..errors import ApiError
from ..database import get_db
from ai_engine.market.client import MarketBrief, MarketIntelligence
from ai_engine.market.render import render_markdown
from ai_engine.market.types import SearchUnavailable
from ..models import Application, Issue, User
from ..services.data import get_app, user_sims
from ai_engine.llm.client import LLMClient, LLMConfig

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


@router.get("/store/{application_id}")
def store_analysis(application_id: str, user: User = Depends(current_user), db=Depends(get_db)):
    """Build a sourced store brief from the latest completed run plus live market sources."""
    application = get_app(db, user, application_id)
    sims = user_sims(db, user, application_id)
    finished = next((s for s in sims if s.simulation_status == "completed"), None)
    issues = list(db.scalars(select(Issue).where(Issue.simulation_id == finished.simulation_id))) if finished else []
    issue_rows = [{"issue_id": i.issue_id, "type": i.issue_type, "severity": i.severity,
                   "description": i.description, "page_url": i.page_url, "code": i.code} for i in issues]
    query = f"{application.application_name} website store products pricing customer reviews checkout payment accessibility"
    from ai_engine.market.client import MarketBrief, MarketIntelligence
    client = MarketIntelligence()
    try:
        brief = MarketBrief(product=application.application_name, queries=[query], max_sources=8)
        report = client.research(brief)
        try:
            markdown = render_markdown(report) if report.status == "ok" else ""
        except Exception:
            markdown = ""
        notes = list(report.notes) if report.status == "ok" else ["Market research is unavailable. No market claims were generated."]
        source_rows = _sources(report)
        synthesis = None
        if report.status == "ok" and report.rendered_sources:
            # Only pass actual audit findings and retrieved, numbered source material. The model may explain
            # evidence and uncertainty, but it cannot create unsupported market claims.
            try:
                markdown = render_markdown(report)
            except Exception:
                markdown = ""
            source_rows = _sources(report)
            llm = LLMClient(LLMConfig.from_env())
            if llm.ready:
                prompt = ("Write a concise market/segment/competitor and usability/checkout/accessibility analysis "
                          "using ONLY the supplied audit findings and numbered source records. Every factual claim "
                          "must end with a source number like [1]. Never invent competitors, prices, segments, or "
                          "claims absent from evidence. Clearly separate observed audit findings from sourced market "
                          "facts and say when evidence is insufficient. Return JSON {analysis: string}.\n"
                          + __import__("json").dumps({"audit_findings": issue_rows, "numbered_sources": source_rows,
                                                       "source_report": markdown}, ensure_ascii=False))
                try:
                    answer = llm.complete_json("You are a cautious, source-grounded market analyst.", prompt, max_tokens=1200)
                    synthesis = str(answer.get("analysis") or "").strip() or None
                except Exception:
                    log.exception("market synthesis model call failed")
                    notes.append("The model analysis did not finish. Numbered source evidence is available below.")
            else:
                notes.append("Model synthesis is unavailable. Numbered source evidence is available below.")
        return {"application_id": application.application_id, "application_name": application.application_name,
                "target_url": application.target_url, "run_id": finished.simulation_id if finished else None,
                "run_status": finished.simulation_status if finished else None, "audit_findings": issue_rows,
                "market": {"status": report.status, "markdown": markdown, "synthesis": synthesis, "sources": source_rows if report.status == "ok" else _sources(report),
                           "notes": notes, "generated_at": report.generated_at}}
    except SearchUnavailable as exc:
        return {"application_id": application.application_id, "application_name": application.application_name,
                "target_url": application.target_url, "run_id": finished.simulation_id if finished else None,
                "run_status": finished.simulation_status if finished else None, "audit_findings": issue_rows,
                "market": {"status": "unavailable", "markdown": "", "sources": [],
                           "notes": [str(exc)[:200]], "generated_at": ""}}
    finally:
        client.close()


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
