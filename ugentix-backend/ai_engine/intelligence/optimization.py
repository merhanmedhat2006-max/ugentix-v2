"""Turn the run's findings into a defensible plan: what to fix, in what order, and what it costs.

The problem is stated explicitly (objective, constraints, assumptions) and solved exactly, then swept for the
trade-offs a reader would want to argue with: the impact-versus-effort front, and how far the weights can move
before the plan changes. OR-Tools is used as an independent cross-check when it is installed; the answer stands on
its own without it.
"""
from __future__ import annotations

from typing import Any, Sequence

from ..optimize import (Improvement, Problem, Weights, default_budget_levels, flip_points, one_at_a_time,
                        pareto_front, render_alternatives, render_plan, render_sensitivity, solve)
from ..optimize.ortools_backend import available as ortools_available

SEVERITY = {"high": 8.0, "medium": 4.0, "low": 1.0}
#: Rough engineering effort per severity, in hours, before the number of affected pages is folded in.
BASE_HOURS = {"high": 8.0, "medium": 4.0, "low": 2.0}
#: How much a fix is expected to move the needle, per severity, on a 0..1 scale.
BASE_IMPACT = {"high": 0.85, "medium": 0.55, "low": 0.25}
#: Chance a fix of this kind introduces a regression (touching scripts and layout is riskier than a label).
RISK = {
    "mixed_content": 0.35, "failed_requests": 0.35, "console_errors": 0.3, "script_errors": 0.3,
    "page_not_loaded": 0.25, "server_error": 0.2, "slow_page": 0.3, "form_no_validation": 0.4,
    "empty_form_accepted": 0.4, "control_unresponsive": 0.25, "keyboard_trap": 0.3, "zoom_blocked": 0.1,
}


def _effort(finding: dict) -> float:
    pages = max(1, len(finding.get("affected_pages") or []))
    return round(BASE_HOURS.get(str(finding.get("severity")), 4.0) * (1.0 + 0.15 * (pages - 1)), 2)


def _market_terms(segments: Sequence[dict], market_terms: Sequence[str]) -> list[str]:
    """The words a buyer actually uses, taken from the customer segments (or passed in directly)."""
    terms = [str(t).strip().lower() for t in (market_terms or []) if str(t).strip()]
    for seg in segments or []:
        terms += [str(t).strip().lower() for t in (seg.get("top_terms") or []) if str(t).strip()]
    return sorted(set(terms))


def _impact(finding: dict, segments: Sequence[dict],
            market_terms: Sequence[str] = ()) -> tuple[float, dict[str, float]]:
    base = BASE_IMPACT.get(str(finding.get("severity")), 0.5)
    pages = max(1, len(finding.get("affected_pages") or []))
    boost = min(0.15, 0.03 * (pages - 1))
    text = f"{finding.get('description', '')} {' '.join(finding.get('affected_pages') or [])}".lower()
    segment_impact: dict[str, float] = {}
    for seg in segments or []:
        terms = [str(t).lower() for t in (seg.get("top_terms") or []) if t]
        if terms and any(t in text for t in terms):
            segment_impact[str(seg.get("id") or seg.get("label"))] = round(float(seg.get("share") or 0.0) or 0.3, 3)
    hits = [t for t in market_terms if t and t in text]
    if market_terms and hits:
        boost += 0.25 * (len(hits) / max(1, len(market_terms)))
    return round(min(1.0, base + boost), 3), segment_impact


def build(findings: Sequence[dict], segments: Sequence[dict] = (), budget_hours: float = 40.0,
          budget_cost: float | None = None, weights: Weights | None = None,
          code_titles: dict[str, str] | None = None, market_terms: Sequence[str] = ()) -> dict[str, Any]:
    """State the problem, solve it, then show the alternatives and how stable the answer is."""
    findings = [f for f in findings or [] if f]
    if not findings:
        return {"status": "nothing_to_plan", "objective": "", "constraints": {}, "assumptions": [],
                "selected": [], "alternatives": [], "sensitivity": {}, "narrative": [],
                "limitations": ["the run found nothing to fix, so there is no plan to build"]}

    titles = code_titles or {}
    terms = _market_terms(segments, market_terms)
    improvements: list[Improvement] = []
    blocked_pages: dict[str, str] = {}
    for f in findings:
        if str(f.get("code")) in ("page_not_loaded", "server_error"):
            for page in f.get("affected_pages") or []:
                blocked_pages[str(page)] = str(f.get("finding_id"))

    for f in findings:
        impact, segment_impact = _impact(f, segments, terms)
        pages = [str(p) for p in (f.get("affected_pages") or [])]
        deps = tuple(sorted({blocked_pages[p] for p in pages
                             if p in blocked_pages and blocked_pages[p] != f.get("finding_id")}))
        improvements.append(Improvement(
            id=str(f.get("finding_id")),
            title=titles.get(str(f.get("code")), str(f.get("code") or "fix")),
            effort_hours=_effort(f),
            cost=0.0,
            impact=impact,
            segment_impact=segment_impact,
            defects=(str(f.get("finding_id")),),
            dependencies=deps,
            risk=RISK.get(str(f.get("code")), 0.2),
            category=str(f.get("issue_type") or ""),
        ))

    mandatory = tuple(str(f.get("finding_id")) for f in findings if str(f.get("severity")) == "high")
    problem = Problem(improvements=improvements, budget_hours=float(budget_hours), budget_cost=budget_cost,
                      mandatory_defects=mandatory, weights=weights or Weights(), name="fix_plan")
    solution = solve(problem)
    notes: list[str] = []
    if not solution.feasible:
        notes.append("the budget cannot cover every serious defect, so the plan was re-solved without the "
                     "must-fix constraint and the uncovered ones are listed")
        problem = Problem(improvements=improvements, budget_hours=float(budget_hours), budget_cost=budget_cost,
                          weights=weights or Weights(), name="fix_plan")
        solution = solve(problem)

    by_id_f = {str(f.get("finding_id")): f for f in findings}
    plain_improvements = [Improvement(id=imp.id, title=imp.title, effort_hours=imp.effort_hours, cost=imp.cost,
                                      impact=_impact(by_id_f[imp.id], segments, [])[0],
                                      segment_impact=imp.segment_impact, defects=imp.defects,
                                      dependencies=imp.dependencies, risk=imp.risk, category=imp.category)
                          for imp in improvements]
    plain_problem = Problem(improvements=plain_improvements, budget_hours=float(budget_hours),
                            budget_cost=budget_cost, weights=weights or Weights(), name="fix_plan")
    plain_solution = solve(plain_problem)
    market_effect = {
        "terms_used": len(terms),
        "findings_touched": sum(1 for f in findings
                                if any(t in f"{f.get('description', '')} {' '.join(f.get('affected_pages') or [])}".lower()
                                       for t in terms)),
        "changed_selection": sorted(plain_solution.selected) != sorted(solution.selected),
        "changed_order": False,
        "reason": "",
    }
    by_id = {str(f.get("finding_id")): f for f in findings}
    values = problem.values()
    selected_rows = []
    for imp_id in solution.selected:
        imp = problem.by_id[imp_id]
        finding = by_id.get(imp_id, {})
        value = values.get(imp_id, 0.0)
        per_hour = round(value / imp.effort_hours, 3) if imp.effort_hours else value
        selected_rows.append({
            "finding_id": imp_id, "code": finding.get("code"), "title": imp.title,
            "severity": finding.get("severity"), "pages": len(finding.get("affected_pages") or []),
            "effort_hours": imp.effort_hours, "impact": imp.impact, "risk": imp.risk,
            "value": round(value, 4), "value_per_hour": per_hour,
            "dependencies": list(imp.dependencies), "segments": list(imp.segment_impact),
            "reason": (f"closes a {finding.get('severity')} defect on {len(finding.get('affected_pages') or [])} page(s); "
                       f"{per_hour} value per hour at the current weights"),
        })
    plain_by_hour = sorted((imp.id for imp in plain_problem.improvements), key=lambda i: -plain_problem.value(plain_problem.by_id[i]))
    market_effect["changed_order"] = [r["finding_id"] for r in selected_rows] != [i for i in plain_by_hour if i in set(solution.selected)]
    if not terms:
        market_effect["reason"] = ("no customer segments could be derived from the market evidence, so the market "
                                   "layer added no weight to any fix")
    elif not market_effect["findings_touched"]:
        market_effect["reason"] = ("the customer words in the evidence do not appear in any defect the run found, so "
                                   "the market layer added no weight to any fix")
    elif not market_effect["changed_selection"] and not market_effect["changed_order"]:
        market_effect["reason"] = (f"the market words touched {market_effect['findings_touched']} defect(s) but the "
                                   f"same fixes win with and without them")
    else:
        market_effect["reason"] = (f"the market words touched {market_effect['findings_touched']} defect(s) and "
                                   f"changed which fixes win the budget")
    # A prerequisite must appear before the action that depends on it.
    pending = sorted(selected_rows, key=lambda r: -r["value_per_hour"])
    selected_rows = []
    while pending:
        done = {r["finding_id"] for r in selected_rows}
        ready = next((r for r in pending if set(r["dependencies"]) <= done), None)
        if ready is None:
            notes.append("dependency cycle: execution order requires manual review")
            selected_rows.extend(pending)
            break
        selected_rows.append(ready)
        pending.remove(ready)
    order = {row["finding_id"]: i + 1 for i, row in enumerate(selected_rows)}
    for row in selected_rows:
        row["order"] = order[row["finding_id"]]

    left_out = [{"finding_id": imp.id, "code": by_id.get(imp.id, {}).get("code"), "title": imp.title,
                 "effort_hours": imp.effort_hours, "value": round(values.get(imp.id, 0.0), 4),
                 "reason": "did not fit the budget at the current weights"}
                for imp in problem.improvements if imp.id not in set(solution.selected)]

    try:
        front = pareto_front(problem)
        alternatives = [{"label": p.label, "hours": round(p.effort_hours, 2), "impact": round(p.impact, 3),
                         "risk": round(p.risk, 3), "items": len(p.selected), "selected": list(p.selected)}
                        for p in front]
    except Exception as exc:
        alternatives, notes = [], notes + [f"the impact-versus-effort sweep did not finish ({type(exc).__name__})"]

    try:
        sensitivity = one_at_a_time(problem)
        sens = {"summary": sensitivity.summary(), "robust": list(sensitivity.robust),
                "fragile": list(sensitivity.fragile), "flips": flip_points(sensitivity)[:6],
                "frequency": {k: round(v, 3) for k, v in sensitivity.frequency.items()}}
    except Exception as exc:
        sens, notes = {}, notes + [f"the sensitivity sweep did not finish ({type(exc).__name__})"]

    narrative = [render_plan(problem, solution)]
    if alternatives:
        narrative.append(render_alternatives(pareto_front(problem)))
    if sens:
        narrative.append(render_sensitivity(one_at_a_time(problem)))

    return {
        "status": "computed",
        "objective": ("maximise the weighted value of the fixes chosen: defect severity and how many visitors meet it, "
                      "minus the effort they take and the risk of breaking something else"),
        "constraints": {"budget_hours": float(budget_hours), "budget_cost": budget_cost,
                        "must_fix_serious_defects": list(mandatory), "one_fix_per_finding": True,
                        "dependencies_respected": True},
        "assumptions": [
            f"effort is an estimate from severity and page count ({', '.join(f'{k}: {v}h' for k, v in BASE_HOURS.items())}), "
            "not a measured build time",
            "impact is an expected gain on a 0..1 scale, derived from severity and how many pages are affected",
            "market segments only add weight to a fix when the segment's own vocabulary appears in the defect text",
        ],
        "method": {"solver": solution.method, "proven_optimal": solution.proven_optimal,
                   "bound": round(solution.bound, 4), "nodes_explored": solution.nodes_explored,
                   "ortools_available": ortools_available()},
        "totals": {"selected": len(solution.selected), "value": round(solution.value, 4),
                   "impact": round(solution.impact, 4), "hours": round(solution.effort_hours, 2),
                   "risk": round(solution.risk, 4), "feasible": solution.feasible},
        "selected": selected_rows,
        "left_out": left_out,
        "uncovered_mandatory": sorted(set(mandatory) - set(solution.selected)),
        "market_effect": market_effect,
        "alternatives": alternatives,
        "sensitivity": sens,
        "budget_levels": [round(x, 2) for x in default_budget_levels(problem)],
        "narrative": narrative,
        "notes": notes + list(solution.notes),
        "limitations": ["the plan optimises what the run measured; a defect nobody triggered is not in it"],
    }
