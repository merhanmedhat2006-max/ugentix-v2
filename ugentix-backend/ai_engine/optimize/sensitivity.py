"""Sensitivity analysis: does the plan survive a change of mind?

A recommendation is only useful if the team can see which parts of it are
robust. Two analyses, both re-solving the same exact problem:

* one-at-a-time: move each objective weight up and down by a percentage and
  record which improvements enter and leave the plan;
* weight sweep: push one weight across a range and watch the plan change.

Output is a `SensitivityReport` with per-item selection frequency, the items
that never move (robust) and the items that appear only under some weights
(fragile, i.e. a judgement call for the team rather than a finding).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .model import Problem, Weights
from .solver import SelectionSolver, Solution

AXES = ("impact", "segment", "effort", "risk")
FLOOR = 0.01


@dataclass
class SweepPoint:
    """One re-solve under different weights."""

    label: str
    axis: str
    weight_value: float
    selected: list[str]
    value: float
    effort_hours: float
    impact: float
    entered: list[str] = field(default_factory=list)
    left: list[str] = field(default_factory=list)
    proven_optimal: bool = True

    @property
    def changed(self) -> bool:
        return bool(self.entered or self.left)

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "axis": self.axis,
            "weight_value": round(self.weight_value, 4),
            "selected": list(self.selected),
            "value": round(self.value, 6),
            "effort_hours": round(self.effort_hours, 2),
            "impact": round(self.impact, 4),
            "entered": list(self.entered),
            "left": list(self.left),
            "proven_optimal": self.proven_optimal,
        }


@dataclass
class SensitivityReport:
    """Baseline plan plus everything the sweeps learned about it."""

    baseline: SweepPoint
    points: list[SweepPoint]
    frequency: dict[str, float]
    robust: list[str]
    fragile: list[str]
    never: list[str]

    def summary(self) -> str:
        if not self.points:
            return "no sweeps run"
        unstable = [p for p in self.points if p.changed]
        parts = [f"{len(self.baseline.selected)} item(s) in the baseline plan"]
        parts.append(f"{len(self.robust)} robust")
        if self.fragile:
            parts.append(f"{len(self.fragile)} weight-dependent: " + ", ".join(self.fragile))
        parts.append(f"{len(unstable)}/{len(self.points)} sweeps changed the plan")
        return "; ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline": self.baseline.to_dict(),
            "points": [p.to_dict() for p in self.points],
            "frequency": {k: round(v, 3) for k, v in sorted(self.frequency.items())},
            "robust": list(self.robust),
            "fragile": list(self.fragile),
            "never": list(self.never),
            "summary": self.summary(),
        }


def _point(label: str, axis: str, weight_value: float, solution: Solution,
           baseline: set[str]) -> SweepPoint:
    chosen = set(solution.selected)
    return SweepPoint(
        label=label, axis=axis, weight_value=weight_value, selected=sorted(chosen),
        value=solution.value, effort_hours=solution.effort_hours, impact=solution.impact,
        entered=sorted(chosen - baseline), left=sorted(baseline - chosen),
        proven_optimal=solution.proven_optimal,
    )


def _solve_with(problem: Problem, weights: Weights, max_nodes: int) -> Solution:
    return SelectionSolver(problem, weights, max_nodes=max_nodes).solve()


def baseline_point(problem: Problem, max_nodes: int = 200_000) -> tuple[SweepPoint, Solution]:
    solution = _solve_with(problem, problem.weights, max_nodes)
    point = _point("baseline", "baseline", 1.0, solution, set(solution.selected))
    return point, solution


def weight_sweep(problem: Problem, axis: str, values: Iterable[float],
                 *, max_nodes: int = 200_000) -> list[SweepPoint]:
    """Re-solve with `axis` set to each value (others unchanged)."""
    if axis not in AXES:
        raise ValueError(f"axis must be one of {AXES}")
    baseline = set(_solve_with(problem, problem.weights, max_nodes).selected)
    points = []
    for value in values:
        weights = problem.weights.replace(**{axis: max(FLOOR, float(value))})
        solution = _solve_with(problem, weights, max_nodes)
        points.append(_point(f"{axis}={value:g}", axis, float(value), solution, baseline))
    return points


def one_at_a_time(problem: Problem, deltas: Iterable[float] = (-0.5, -0.25, 0.25, 0.5),
                  *, max_nodes: int = 200_000) -> SensitivityReport:
    """Perturb each weight by each relative delta and compare with the baseline."""
    base_point, _ = baseline_point(problem, max_nodes)
    baseline = set(base_point.selected)
    base_weights = problem.weights
    points: list[SweepPoint] = []
    for axis in AXES:
        original = getattr(base_weights, axis)
        for delta in deltas:
            value = max(FLOOR, original * (1.0 + float(delta)))
            weights = base_weights.replace(**{axis: value})
            solution = _solve_with(problem, weights, max_nodes)
            label = f"{axis} {original:g} -> {value:g} ({delta:+.0%})"
            points.append(_point(label, axis, value, solution, baseline))
    return _report(problem, base_point, points)


def scenario_report(problem: Problem, scenarios: dict[str, Weights],
                    *, max_nodes: int = 200_000) -> SensitivityReport:
    """Sensitivity across named scenarios instead of weight deltas."""
    base_point, _ = baseline_point(problem, max_nodes)
    baseline = set(base_point.selected)
    points = []
    for label, weights in scenarios.items():
        solution = _solve_with(problem, weights, max_nodes)
        points.append(_point(label, "scenario", 1.0, solution, baseline))
    return _report(problem, base_point, points)


def _report(problem: Problem, base_point: SweepPoint, points: list[SweepPoint]) -> SensitivityReport:
    counts: dict[str, int] = {imp.id: 0 for imp in problem.improvements}
    for point in points:
        for item in point.selected:
            counts[item] = counts.get(item, 0) + 1
    total = len(points) or 1
    frequency = {item: counts[item] / total for item in counts}
    robust = sorted(i for i, f in frequency.items() if f >= 0.8)
    never = sorted(i for i, f in frequency.items() if f <= 0.0)
    fragile = sorted(i for i, f in frequency.items() if 0.0 < f < 0.8)
    return SensitivityReport(baseline=base_point, points=points, frequency=frequency,
                             robust=robust, fragile=fragile, never=never)


def flip_points(report: SensitivityReport) -> list[dict[str, Any]]:
    """The sweeps where the plan changed, with what moved."""
    return [{"label": p.label, "entered": p.entered, "left": p.left}
            for p in report.points if p.changed]
