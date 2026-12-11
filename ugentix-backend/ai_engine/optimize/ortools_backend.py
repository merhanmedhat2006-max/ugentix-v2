"""Optional OR-Tools CP-SAT backend for the same selection problem.

The pure-Python solver in `solver.py` is the real implementation: it needs no
extra dependency and the repo's requirements.txt stays untouched. When OR-Tools
is installed this backend models the identical problem so the two can be
cross-checked (the test suite compares them when OR-Tools is importable).

Scaling: CP-SAT needs integers, so efforts are scaled by 1000, costs and values
by 1e6. The solution is re-scored with `evaluate()` afterwards, so the returned
numbers come from the same code path as every other solution.
"""
from __future__ import annotations

import importlib.util
from typing import Any

from .model import Problem, Weights
from .solver import Solution, evaluate

EFFORT_SCALE = 1_000
VALUE_SCALE = 1_000_000


def available() -> bool:
    """True when OR-Tools CP-SAT can be imported in this environment."""
    try:
        return importlib.util.find_spec("ortools.sat.python.cp_model") is not None
    except Exception:  # a broken install reports as absent rather than crashing the caller
        return False


def solve_ortools(problem: Problem, weights: Weights | None = None,
                  time_limit_seconds: float = 10.0, workers: int = 1) -> Solution:
    """Solve with CP-SAT; raises ImportError when ortools is not installed."""
    try:
        from ortools.sat.python import cp_model  # noqa: PLC0415
    except Exception as exc:  # pragma: no cover - depends on the environment
        raise ImportError("ortools is not installed; use ai_engine.optimize.solver instead") from exc

    weights = weights or problem.weights
    values = problem.values(weights)
    model = cp_model.CpModel()
    x = {imp.id: model.NewBoolVar(f"x_{imp.id}") for imp in problem.improvements}

    # effort and money budgets
    model.Add(sum(int(round(imp.effort_hours * EFFORT_SCALE)) * x[imp.id]
                  for imp in problem.improvements)
              <= int(round(problem.budget_hours * EFFORT_SCALE)))
    if problem.budget_cost is not None:
        model.Add(sum(int(round(imp.cost * VALUE_SCALE)) * x[imp.id] for imp in problem.improvements)
                  <= int(round(problem.budget_cost * VALUE_SCALE)))

    # dependencies and conflicts
    for imp in problem.improvements:
        for dep in imp.dependencies:
            model.Add(x[imp.id] <= x[dep])
        for other in imp.conflicts:
            if imp.id < other:
                model.Add(x[imp.id] + x[other] <= 1)

    # mandatory defects
    for defect in problem.mandatory_defects:
        coverers = problem.coverers(defect)
        if coverers:
            model.Add(sum(x[c] for c in coverers) >= 1)

    # segment floors
    for segment, target in problem.segment_targets.items():
        involved = [imp for imp in problem.improvements if segment in imp.segment_impact]
        if not involved:
            model.Add(int(round(target * VALUE_SCALE)) <= 0)
            continue
        model.Add(sum(int(round(imp.segment_impact[segment] * VALUE_SCALE)) * x[imp.id]
                      for imp in involved) >= int(round(target * VALUE_SCALE)))

    model.Maximize(sum(int(round(values[imp.id] * VALUE_SCALE)) * x[imp.id]
                       for imp in problem.improvements))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_seconds)
    solver.parameters.num_search_workers = int(workers)
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return Solution(selected=[], feasible=False, proven_optimal=False, method="ortools",
                        notes=[f"CP-SAT status: {solver.StatusName(status)}"])

    chosen = [imp.id for imp in problem.improvements if solver.Value(x[imp.id]) == 1]
    solution = evaluate(problem, chosen, weights=weights, method="ortools")
    solution.proven_optimal = status == cp_model.OPTIMAL
    solution.nodes_explored = int(solver.NumBranches())
    solution.bound = float(solver.ObjectiveValue()) / VALUE_SCALE
    return solution


def compare_with_pure(problem: Problem, weights: Weights | None = None,
                      time_limit_seconds: float = 10.0) -> dict[str, Any]:
    """Run both backends and report whether they agree on the optimum value."""
    from .solver import SelectionSolver  # noqa: PLC0415 - avoid a cycle at import time

    pure = SelectionSolver(problem, weights).solve()
    mixed = solve_ortools(problem, weights, time_limit_seconds=time_limit_seconds)
    return {
        "pure_value": round(pure.value, 6),
        "ortools_value": round(mixed.value, 6),
        "agree": abs(pure.value - mixed.value) <= 1e-4,
        "pure_selected": pure.selected,
        "ortools_selected": mixed.selected,
    }
