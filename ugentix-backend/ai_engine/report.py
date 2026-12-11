"""Report Generator (INTERFACES.md 1.3-G): combines results, issues, metrics and feedback into a Testing Report (2.8).

Two sections exist for the persona comparison (ai_engine/cognitive):

    issues_by_agent    which agents reported each issue, so a defect nobody but the price hunter hit is not
                       presented as a defect for everyone
    persona_comparison the same frictions grouped by page and classified universal / persona_specific /
                       insufficient_evidence, plus where each persona gave up
"""
import re
from datetime import datetime, timezone


WEIGHT = {"high": 8, "medium": 4, "low": 1}
CLASSIFICATIONS = ("universal", "persona_specific", "insufficient_evidence")


def health_score(findings: list[dict]) -> int:
    """One penalty per root cause, not per page: the same broken request on 24 pages is one defect."""
    return max(0, 100 - sum(WEIGHT[f["severity"]] for f in findings))


def root_cause(issue: dict) -> str:
    """A signature that ignores where the defect was seen.

    Two issues with the same signature are the same defect on different pages: the URLs, the counts and the page
    names are stripped before comparing, so "1 resource request(s) failed ... jquery.min.js (mixed-content)" on 24
    catalogue pages becomes one finding with 24 affected pages.
    """
    text = str(issue.get("description") or "").lower()
    text = re.sub(r"https?://\S+", " ", text)      # the page and the resource are not part of the cause
    text = re.sub(r"\b\d+\b", " ", text)          # counts differ per page
    text = text.replace("on this page", " ")
    text = re.sub(r"\bon\s*,", " ", text)          # "On <url>," loses its URL and leaves "on ,"
    text = re.sub(r"[^a-z ]+", " ", text)            # punctuation and quotes differ between detectors
    text = " ".join(text.split())
    # The first words name the cause; the tail differs per page, so it is not part of the signature.
    return f"{issue.get('issue_type', '')}|{' '.join(text.split()[:6])}"


def group_findings(issues: list[dict]) -> list[dict]:
    """Group the run's issues by defect code, keeping every page and every visitor that saw it.

    The code is the identity the detector emits, so the same mixed-content block reported once as a failed request
    and once as a console error is one finding. Issues without a code fall back to the text signature.
    """
    groups: dict[str, list[dict]] = {}
    for issue in issues:
        key = str(issue.get("code") or "") or root_cause(issue)
        groups.setdefault(key, []).append(issue)
    out = []
    for key, items in groups.items():
        pages = sorted({str(i.get("page_url") or "") for i in items if i.get("page_url")})
        severity = max((str(i.get("severity") or "low") for i in items), key=lambda s: WEIGHT.get(s, 0))
        out.append({
            "finding_id": items[0]["issue_id"],
            "issue_ids": [i["issue_id"] for i in items],
            "issue_type": items[0].get("issue_type", ""),
            "severity": severity,
            "description": items[0].get("description", ""),
            "page_url": pages[0] if pages else "",
            "affected_pages": pages,
            "occurrences": len(items),
            "related_agents": sorted({a for i in items for a in (i.get("related_agents") or [])}),
            "recommendation": next((i.get("recommendation") for i in items if i.get("recommendation")), None),
            "code": key,
            "params": dict(items[0].get("params") or {}),
            "signature": key,
        })
    out.sort(key=lambda f: (-WEIGHT.get(f["severity"], 0), -f["occurrences"]))
    return out


def attributed(issues: list[dict]) -> list[dict]:
    """Every issue with the list of agents that hit it (``related_agents``), keeping the row's other fields."""
    out = []
    for i in issues:
        agents = list(i.get("related_agents") or [])
        if not agents and i.get("related_agent"):
            agents = [i["related_agent"]]
        out.append({**i, "related_agents": agents})
    return out


def persona_section(comparison: dict | None) -> dict:
    """The 'for whom' section. Empty when the run had no persona layer or no persona reached a page twice."""
    if not comparison:
        return {}
    points = list(comparison.get("points") or [])
    counts = comparison.get("counts") or {c: sum(1 for p in points if p.get("classification") == c)
                                          for c in CLASSIFICATIONS}
    return {
        "counts": counts,
        "total_points": len(points),
        "persona_ids": list(comparison.get("persona_ids") or []),
        "headline_lines": list(comparison.get("headline_lines") or []),
        "points": points,
        "surrender_map": dict(comparison.get("surrender_map") or {}),
        "by_persona": dict(comparison.get("by_persona") or {}),
        "feature_counts": dict(comparison.get("feature_counts") or {}),
        "universal": [p for p in points if p.get("classification") == "universal"],
        "persona_specific": [p for p in points if p.get("classification") == "persona_specific"],
        "insufficient_evidence": [p for p in points if p.get("classification") == "insufficient_evidence"],
    }


def build_report(test_id: str, status: str, issues: list[dict], metrics: list[dict], feedback: list[dict],
                 steps_by_agent: dict[str, list], pages: list[str], notes: list[str], ai: dict | None = None,
                 comparison: dict | None = None) -> dict:
    issues = attributed(issues)
    findings = group_findings(issues)
    by_sev = {s: sum(1 for f in findings if f["severity"] == s) for s in ("high", "medium", "low")}
    by_type: dict[str, int] = {}
    for f in findings:
        by_type[f["issue_type"]] = by_type.get(f["issue_type"], 0) + 1
    recs = [{"issue_type": f["issue_type"], "text": f["recommendation"], "issue_count": f["occurrences"]}
            for f in findings if f.get("recommendation")]
    issues_by_agent: dict[str, list] = {}
    for i in issues:
        for agent in i["related_agents"]:
            issues_by_agent.setdefault(agent, []).append(i["issue_id"])
    return {
        "report_id": f"report_{test_id}", "test_id": test_id, "simulation_status": status,
        "detected_issues": issues, "performance_metrics": metrics, "agent_feedback": feedback,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "health_score": health_score(findings), "issues_by_severity": by_sev, "issues_by_type": by_type,
            # What to show a reader: one row per root cause, with the pages it affects.
            "findings": findings, "finding_count": len(findings), "issue_rows": len(issues),
            "pages_visited": len(pages), "pages": pages,
            "actions_by_agent": {a: {"total": len(s), "failed": sum(1 for x in s if not x.ok)} for a, s in steps_by_agent.items()},
            "issues_by_agent": issues_by_agent,
            "persona_comparison": persona_section(comparison),
            "recommendations": recs, "notes": notes,
            # Written by the LLM layer when a model is configured: mode/model, executive summary, priorities.
            **(ai or {}),
        },
    }
