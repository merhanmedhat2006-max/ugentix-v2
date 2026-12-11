"""Pareto alternatives: several defensible plans, not one "best" answer.

Two ways to get them, both driven by the same exact solver:

* `pareto_front` - epsilon-constraint sweep: solve the impact-only problem at
  increasing effort caps and keep the non-dominated (effort, impact) points.
  This is the plan a team reads when it asks "what do I get for another 20
  hours?".
* `alternatives` - named weight scenarios (impact-first, speed-first,
  risk-averse, segment-focus), then the non-dominated set over
  impact (max), effort (min) and risk (min).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from .model import Problem, Weights
from .solver import SelectionSolver, Solution


@dataclass
class ParetoPoint:
    """One plan on (or off) the front, with the axes used to compare plans."""

    label: str
    effort_hours: float
    impact: float
    risk: float
    cost: float
    value: float
    selected: list[str]
    proven_optimal: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "effort_hours": round(self.effort_hours, 3),
            "impact": round(self.impact, 4),
            "risk": round(self.risk, 4),
            "cost": round(self.cost, 2),
            "value": round(self.value, 6),
            "selected": list(self.selected),
            "proven_optimal": self.proven_optimal,
        }

    @classmethod
    def from_solution(cls, label: str, solution: Solution) -> "ParetoPoint":
        return cls(label=label, effort_hours=solution.effort_hours, impact=solution.impact,
                   risk=solution.risk, cost=solution.cost, value=solution.value,
                   selected=list(solution.selected), proven_optimal=solution.proven_optimal)


def dominates(a: ParetoPoint, b: ParetoPoint, *,
              maximise: Sequence[str] = ("impact",),
              minimise: Sequence[str] = ("effort_hours", "risk")) -> bool:
    """True when `a` is at least as good on every axis and strictly better on one."""
    better = False
    for axis in maximise:
        av, bv = getattr(a, axis), getattr(b, axis)
        if av < bv - 1e-9:
            return False
        if av > bv + 1e-9:
            better = True
    for axis in minimise:
        av, bv = getattr(a, axis), getattr(b, axis)
        if av > bv + 1e-9:
            return False
        if av < bv - 1e-9:
            better = True
    return better


def non_dominated(points: Iterable[ParetoPoint], *,
                  maximise: Sequence[str] = ("impact",),
                  minimise: Sequence[str] = ("effort_hours", "risk")) -> list[ParetoPoint]:
    """Keep the points no other point beats; sorted by effort then impact."""
    pool = list(points)
    front = [p for p in pool
             if not any(dominates(q, p, maximise=maximise, minimise=minimise) for q in pool if q is not p)]
    # drop exact duplicates on the axes, keeping the first label seen
    seen: set[tuple] = set()
    unique = []
    for point in sorted(front, key=lambda p: (p.effort_hours, -p.impact, p.risk, p.label)):
        key = (round(point.effort_hours, 6), round(point.impact, 6), round(point.risk, 6))
        if key not in seen:
            seen.add(key)
            unique.append(point)
    return unique


def _impact_only(problem: Problem) -> Weights:
    return Weights(impact=1.0, segment=0.0, effort=0.0, risk=0.0)


def default_budget_levels(problem: Problem, max_levels: int = 8) -> list[float]:
    """Effort caps worth solving: fractions of the budget plus real item costs."""
    budget = problem.budget_hours
    if budget <= 0:
        return [0.0]
    fractions = [0.25, 0.5, 0.75, 1.0]
    cumulative = sorted({round(imp.effort_hours, 6) for imp in problem.improvements
                         if 0 < imp.effort_hours <= budget})
    levels = {round(budget * f, 6) for f in fractions}
    levels.update(cumulative)
    levels = sorted(lv for lv in levels if lv <= budget)
    if len(levels) > max_levels:
        step = len(levels) / max_levels
        levels = sorted({levels[min(len(levels) - 1, int(i * step))] for i in range(max_levels)} | {budget})
    return [0.0] + levels


def pareto_front(problem: Problem, levels: Sequence[float] | None = None,
                 *, max_nodes: int = 200_000) -> list[ParetoPoint]:
    """Impact-versus-effort front from an epsilon-constraint sweep."""
    caps = list(levels) if levels is not None else default_budget_levels(problem)
    points: list[ParetoPoint] = []
    for cap in sorted({float(c) for c in caps}):
        capped = Problem(
            improvements=problem.improvements,
            budget_hours=cap,
            budget_cost=problem.budget_cost,
            mandatory_defects=problem.mandatory_defects,
            segment_targets=problem.segment_targets,
            weights=_impact_only(problem),
            name=f"{problem.name}@{cap:g}h",
        )
        solution = SelectionSolver(capped, capped.weights, max_nodes=max_nodes).solve()
        if not solution.feasible:
            continue  # a cap that cannot satisfy the must-fix set is not a plan
        points.append(ParetoPoint.from_solution(f"up to {cap:g}h", solution))
    return non_dominated(points, maximise=("impact",), minimise=("effort_hours",))


SCENARIOS: dict[str, Weights] = {
    "impact-first": Weights(impact=1.0, segment=0.2, effort=0.05, risk=0.1),
    "balanced": Weights(impact=1.0, segment=0.5, effort=0.2, risk=0.3),
    "speed-first": Weights(impact=1.0, segment=0.2, effort=1.0, risk=0.2),
    "risk-averse": Weights(impact=1.0, segment=0.3, effort=0.2, risk=1.5),
    "segment-focus": Weights(impact=0.6, segment=1.5, effort=0.2, risk=0.2),
}


def alternatives(problem: Problem, scenarios: dict[str, Weights] | None = None,
                 *, max_nodes: int = 200_000) -> list[ParetoPoint]:
    """Solve each named weight scenario, then keep the non-dominated plans."""
    scenarios = scenarios or SCENARIOS
    points = []
    for label, weights in scenarios.items():
        solution = SelectionSolver(problem, weights, max_nodes=max_nodes).solve()
        if not solution.feasible:
            continue
        points.append(ParetoPoint.from_solution(label, solution))
    return non_dominated(points, maximise=("impact",), minimise=("effort_hours", "risk"))


def compare(points: Iterable[ParetoPoint]) -> list[dict[str, Any]]:
    """Rows for a table: each plan and the items that make it different."""
    pool = list(points)
    common = set(pool[0].selected) if pool else set()
    for point in pool[1:]:
        common &= set(point.selected)
    rows = []
    for point in pool:
        rows.append({
            "label": point.label,
            "effort_hours": round(point.effort_hours, 2),
            "impact": round(point.impact, 3),
            "risk": round(point.risk, 3),
            "items": len(point.selected),
            "unique_to_this_plan": sorted(set(point.selected) - common),
        })
    return rows
