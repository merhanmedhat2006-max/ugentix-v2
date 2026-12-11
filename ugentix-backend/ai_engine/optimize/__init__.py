"""UGENTIX improvement selection: what to fix first, under a real budget.

    from ai_engine.optimize import Problem, Improvement, solve, pareto_front, one_at_a_time

Inputs are explicit (effort, impact, defects, segments, dependencies). The
solver is exact pure Python; OR-Tools is an optional cross-check. Every result
carries its own justification: the value of each item, the bound it was proven
against, the alternatives and how stable the plan is under different weights.
"""
from __future__ import annotations

from .explain import render_alternatives, render_all, render_plan, render_sensitivity, report_block
from .model import Defect, Improvement, Problem, SelectionError, Weights
from .pareto import (
    ParetoPoint,
    alternatives,
    compare,
    default_budget_levels,
    dominates,
    non_dominated,
    pareto_front,
)
from .sensitivity import (
    SensitivityReport,
    SweepPoint,
    baseline_point,
    flip_points,
    one_at_a_time,
    scenario_report,
    weight_sweep,
)
from .solver import SelectionSolver, Solution, evaluate, solve, verify

__all__ = [
    "Defect",
    "Improvement",
    "ParetoPoint",
    "Problem",
    "SelectionError",
    "SelectionSolver",
    "SensitivityReport",
    "Solution",
    "SweepPoint",
    "Weights",
    "alternatives",
    "baseline_point",
    "compare",
    "default_budget_levels",
    "dominates",
    "evaluate",
    "flip_points",
    "non_dominated",
    "one_at_a_time",
    "pareto_front",
    "render_alternatives",
    "render_all",
    "render_plan",
    "render_sensitivity",
    "report_block",
    "scenario_report",
    "solve",
    "verify",
    "weight_sweep",
]
