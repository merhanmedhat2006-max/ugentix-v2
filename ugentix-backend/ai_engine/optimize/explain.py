"""Turn a solution, its alternatives and its sensitivity into text a person reads.

The report layer should not re-derive anything: it gets a dict with the plan,
the reasoning (value per item, effort, covered defects), the Pareto
alternatives and the stability verdict.
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

from .model import Problem
from .pareto import ParetoPoint
from .sensitivity import SensitivityReport
from .solver import Solution


def _hours(value: float) -> str:
    return f"{value:.1f}h".replace(".0h", "h")


def render_plan(problem: Problem, solution: Solution, *, limit: int | None = None) -> str:
    """A plain-text plan: what to do first, why, and what did not fit."""
    by_id = problem.by_id
    lines: list[str] = []
    if not solution.selected:
        lines.append("No improvements selected.")
        for note in solution.notes:
            lines.append(f"  - {note}")
        return "\n".join(lines)

    lines.append(f"Plan ({problem.name}): {len(solution.selected)} improvement(s), "
                 f"{_hours(solution.effort_hours)} of {_hours(problem.budget_hours)}")
    items = sorted(solution.selected, key=lambda i: (-problem.value(by_id[i]), i))
    if limit is not None:
        items = items[:limit]
    for rank, item_id in enumerate(items, 1):
        imp = by_id[item_id]
        why = []
        if imp.defects:
            why.append("fixes " + ", ".join(imp.defects))
        if imp.segment_impact:
            why.append("helps " + ", ".join(sorted(imp.segment_impact)))
        lines.append(f"{rank}. {imp.label} - {_hours(imp.effort_hours)}, impact {imp.impact:.2f}"
                     + (f" ({'; '.join(why)})" if why else ""))

    left = [imp for imp in problem.improvements if imp.id not in solution.selected]
    if left:
        out = sorted(left, key=lambda i: (-problem.value(i), i.id))
        lines.append("Not selected: " + ", ".join(f"{i.label} ({_hours(i.effort_hours)})" for i in out[:8]))
    if solution.uncovered_mandatory:
        lines.append("MUST-FIX DEFECTS STILL OPEN: " + ", ".join(solution.uncovered_mandatory))
    if not solution.proven_optimal:
        lines.append("This plan is the best found within the search cap, not a proven optimum.")
    for note in solution.notes:
        lines.append(f"Note: {note}")
    return "\n".join(lines)


def render_alternatives(points: Sequence[ParetoPoint]) -> str:
    if not points:
        return "No alternative plans."
    lines = ["Alternatives (non-dominated):"]
    for point in points:
        lines.append(f"- {point.label}: {_hours(point.effort_hours)}, impact {point.impact:.2f}, "
                     f"risk {point.risk:.2f}, {len(point.selected)} item(s)")
    return "\n".join(lines)


def render_sensitivity(report: SensitivityReport) -> str:
    lines = [f"Sensitivity: {report.summary()}"]
    if report.robust:
        lines.append("  Stable under every weight tested: " + ", ".join(report.robust))
    if report.fragile:
        lines.append("  Depends on the weights: " + ", ".join(
            f"{item} ({report.frequency[item]:.0%} of scenarios)" for item in report.fragile))
    if report.never:
        lines.append("  Never selected: " + ", ".join(report.never))
    return "\n".join(lines)


def report_block(problem: Problem, solution: Solution,
                 alternatives_points: Sequence[ParetoPoint] = (),
                 sensitivity: SensitivityReport | None = None) -> dict[str, Any]:
    """Everything the report needs, as plain data."""
    by_id = problem.by_id
    return {
        "problem": problem.name,
        "budget_hours": problem.budget_hours,
        "budget_cost": problem.budget_cost,
        "plan": solution.to_dict(),
        "items": [
            {
                "id": item_id,
                "title": by_id[item_id].label,
                "effort_hours": by_id[item_id].effort_hours,
                "impact": by_id[item_id].impact,
                "value": round(problem.value(by_id[item_id]), 6),
                "defects": list(by_id[item_id].defects),
                "segments": dict(by_id[item_id].segment_impact),
            }
            for item_id in solution.selected
        ],
        "alternatives": [point.to_dict() for point in alternatives_points],
        "sensitivity": sensitivity.to_dict() if sensitivity else None,
        "text": render_plan(problem, solution),
    }


def render_all(problem: Problem, solution: Solution,
               alternatives_points: Iterable[ParetoPoint] = (),
               sensitivity: SensitivityReport | None = None) -> str:
    """One string for a log line or a PDF section."""
    chunks = [render_plan(problem, solution)]
    points = list(alternatives_points)
    if points:
        chunks.append(render_alternatives(points))
    if sensitivity is not None:
        chunks.append(render_sensitivity(sensitivity))
    return "\n\n".join(chunks)
