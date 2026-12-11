"""Exact and greedy selection of improvements under effort/cost budgets.

The exact solver is a branch-and-bound over the dependency DAG: items are
ordered so that a dependency always appears before its dependents, then each
item is tried "included" first and "excluded" second, with three prunes

* fractional-knapsack bound on the value still reachable (ignores dependencies,
  so it can only over-estimate and never cuts a real optimum),
* mandatory-defect coverage: prune when no remaining item can still cover a
  must-fix defect,
* segment targets: prune when the remaining segment impact cannot close the gap.

It is exact when it finishes, and it says so (`proven_optimal`). With a node or
time cap it returns the best solution found and the bound it was still chasing,
rather than pretending to be optimal.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Iterable

from .model import Improvement, Problem, SelectionError, Weights

EPS = 1e-9


@dataclass
class Solution:
    """A chosen set of improvements plus everything needed to judge it."""

    selected: list[str] = field(default_factory=list)
    value: float = 0.0
    effort_hours: float = 0.0
    cost: float = 0.0
    impact: float = 0.0
    risk: float = 0.0
    segments: dict[str, float] = field(default_factory=dict)
    covered_defects: list[str] = field(default_factory=list)
    uncovered_mandatory: list[str] = field(default_factory=list)
    feasible: bool = True
    proven_optimal: bool = True
    bound: float = 0.0
    nodes_explored: int = 0
    method: str = "branch_and_bound"
    notes: list[str] = field(default_factory=list)

    def __len__(self) -> int:
        # NB: an empty plan is falsy, so callers must test `is not None`, never truthiness.
        return len(self.selected)

    def to_dict(self) -> dict[str, Any]:
        return {
            "selected": list(self.selected),
            "value": round(self.value, 6),
            "effort_hours": round(self.effort_hours, 3),
            "cost": round(self.cost, 2),
            "impact": round(self.impact, 4),
            "risk": round(self.risk, 4),
            "segments": {k: round(v, 4) for k, v in sorted(self.segments.items())},
            "covered_defects": list(self.covered_defects),
            "uncovered_mandatory": list(self.uncovered_mandatory),
            "feasible": self.feasible,
            "proven_optimal": self.proven_optimal,
            "bound": round(self.bound, 6),
            "nodes_explored": self.nodes_explored,
            "method": self.method,
            "notes": list(self.notes),
        }


def evaluate(problem: Problem, selected: Iterable[str], *,
             weights: Weights | None = None, method: str = "manual") -> Solution:
    """Score a hand-picked set and check every constraint against it."""
    chosen = sorted(set(selected))
    by_id = problem.by_id
    unknown = [i for i in chosen if i not in by_id]
    if unknown:
        raise SelectionError(f"unknown improvement ids: {unknown}")
    effort = sum(by_id[i].effort_hours for i in chosen)
    cost = sum(by_id[i].cost for i in chosen)
    impact = sum(by_id[i].impact for i in chosen)
    weighted_risk = sum(by_id[i].risk * by_id[i].impact for i in chosen)
    risk = (weighted_risk / impact) if impact > 0 else 0.0
    segments: dict[str, float] = {}
    defects: set[str] = set()
    for i in chosen:
        for segment, value in by_id[i].segment_impact.items():
            segments[segment] = segments.get(segment, 0.0) + float(value)
        defects.update(by_id[i].defects)
    uncovered = [d for d in problem.mandatory_defects if d not in defects]
    notes: list[str] = []
    feasible = True
    if effort > problem.budget_hours + EPS:
        feasible = False
        notes.append(f"over the hour budget: {effort:.1f}h > {problem.budget_hours:.1f}h")
    if problem.budget_cost is not None and cost > problem.budget_cost + EPS:
        feasible = False
        notes.append(f"over the money budget: {cost:.2f} > {problem.budget_cost:.2f}")
    missing_deps = sorted({dep for i in chosen for dep in by_id[i].dependencies if dep not in chosen})
    if missing_deps:
        feasible = False
        notes.append("missing dependencies: " + ", ".join(missing_deps))
    conflicts = problem.conflicts_in(chosen)
    if conflicts:
        feasible = False
        notes.append("conflicting pair(s): " + ", ".join(f"{a}+{b}" for a, b in conflicts))
    if uncovered:
        feasible = False
        notes.append("must-fix defects not covered: " + ", ".join(uncovered))
    short = [s for s, target in problem.segment_targets.items() if segments.get(s, 0.0) + EPS < target]
    if short:
        feasible = False
        notes.append("segment targets missed: " + ", ".join(short))
    value = sum(problem.value(by_id[i], weights) for i in chosen)
    return Solution(selected=chosen, value=value, effort_hours=effort, cost=cost, impact=impact,
                    risk=risk, segments=segments, covered_defects=sorted(defects),
                    uncovered_mandatory=uncovered, feasible=feasible, proven_optimal=False,
                    bound=value, nodes_explored=0, method=method, notes=notes)


class SelectionSolver:
    """Branch-and-bound selection with an optional node/time cap."""

    def __init__(self, problem: Problem, weights: Weights | None = None,
                 max_nodes: int = 200_000, time_limit_seconds: float | None = None) -> None:
        self.problem = problem
        self.weights = weights or problem.weights
        self.max_nodes = int(max_nodes)
        self.time_limit = time_limit_seconds
        self._values = problem.values(self.weights)
        self._order = self._topological_order()
        self._best: Solution | None = None
        self._best_value = -math.inf
        self._nodes = 0
        self._started = 0.0
        self._aborted = False
        self._root_bound = 0.0

    # ------------------------------------------------------------ ordering
    def _topological_order(self) -> list[Improvement]:
        """Dependencies before dependents, then highest value density first."""
        by_id = self.problem.by_id
        seen: dict[str, int] = {}
        ordered: list[Improvement] = []

        def visit(node: str) -> None:
            if seen.get(node) == 2:
                return
            seen[node] = 1
            for dep in by_id[node].dependencies:
                visit(dep)
            seen[node] = 2
            ordered.append(by_id[node])

        def density(imp: Improvement) -> float:
            value = self._values.get(imp.id, 0.0)
            if imp.effort_hours <= 0:
                return math.inf if value > 0 else -math.inf
            return value / imp.effort_hours

        roots = sorted(self.problem.improvements, key=lambda i: (-density(i), i.id))
        for imp in roots:
            visit(imp.id)
        return ordered

    # ------------------------------------------------------------ solving
    def solve(self) -> Solution:
        """Exact solve within the caps. Empty problem returns an empty solution."""
        self._started = time.monotonic()
        if not self.problem.improvements:
            return Solution(selected=[], feasible=True, proven_optimal=True, method="branch_and_bound")
        self._root_bound = self._fractional_bound(0, self.problem.budget_hours, 0.0, set())
        self._search(0, [], set(), 0.0, 0.0, 0.0, {}, set())
        best = self._best if self._best is not None else Solution(
            selected=[], feasible=False, proven_optimal=False, method="branch_and_bound",
            notes=["no feasible selection found within the budget"])
        best.nodes_explored = self._nodes
        best.proven_optimal = not self._aborted
        best.bound = self._root_bound if self._aborted else best.value
        if self._aborted:
            gap = max(self._root_bound - best.value, 0.0)
            best.notes.append(
                f"stopped after {self._nodes} nodes / {time.monotonic() - self._started:.2f}s; "
                f"the best set found is at most {gap:.4f} of value below the proven upper bound")
        return best

    def _search(self, index: int, chosen: list[str], chosen_set: set[str], effort: float,
                cost: float, value: float, segments: dict[str, float],
                defects: set[str]) -> None:
        self._nodes += 1
        if self._nodes > self.max_nodes or (
                self.time_limit is not None and time.monotonic() - self._started > self.time_limit):
            self._aborted = True
            return
        budget = self.problem.budget_hours
        if effort > budget + EPS:
            return
        if self.problem.budget_cost is not None and cost > self.problem.budget_cost + EPS:
            return

        if self._mandatory_ok(defects) and self._segments_ok(segments):
            if value > self._best_value + EPS or (
                    abs(value - self._best_value) <= EPS
                    and self._best is not None and effort < self._best.effort_hours - EPS):
                self._best = evaluate(self.problem, chosen, weights=self.weights, method="branch_and_bound")
                self._best.proven_optimal = False
                self._best_value = value

        if index >= len(self._order):
            return
        bound = value + self._fractional_bound(index, budget - effort, cost, chosen_set)
        if bound <= self._best_value + EPS:
            return
        if not self._mandatory_possible(index, defects):
            return
        if not self._segments_possible(index, segments):
            return

        item = self._order[index]
        can_include = (all(dep in chosen_set for dep in item.dependencies)
                       and not any(c in chosen_set or c == item.id for c in item.conflicts)
                       and effort + item.effort_hours <= budget + EPS
                       and (self.problem.budget_cost is None
                            or cost + item.cost <= self.problem.budget_cost + EPS))
        if can_include:
            chosen.append(item.id)
            chosen_set.add(item.id)
            new_segments = dict(segments)
            for segment, val in item.segment_impact.items():
                new_segments[segment] = new_segments.get(segment, 0.0) + float(val)
            self._search(index + 1, chosen, chosen_set, effort + item.effort_hours,
                         cost + item.cost, value + self._values.get(item.id, 0.0),
                         new_segments, defects | set(item.defects))
            chosen.pop()
            chosen_set.discard(item.id)
            if self._aborted:
                return
        self._search(index + 1, chosen, chosen_set, effort, cost, value, segments, defects)

    # ------------------------------------------------------------ prunes
    def _mandatory_ok(self, defects: set[str]) -> bool:
        return all(d in defects for d in self.problem.mandatory_defects)

    def _segments_ok(self, segments: dict[str, float]) -> bool:
        return all(segments.get(s, 0.0) + EPS >= target
                   for s, target in self.problem.segment_targets.items())

    def _mandatory_possible(self, index: int, defects: set[str]) -> bool:
        missing = [d for d in self.problem.mandatory_defects if d not in defects]
        if not missing:
            return True
        remaining = {imp.id for imp in self._order[index:]}
        for defect in missing:
            if not any(cid in remaining for cid in self.problem.coverers(defect)):
                return False
        return True

    def _segments_possible(self, index: int, segments: dict[str, float]) -> bool:
        if not self.problem.segment_targets:
            return True
        reachable: dict[str, float] = {}
        for imp in self._order[index:]:
            for segment, value in imp.segment_impact.items():
                reachable[segment] = reachable.get(segment, 0.0) + float(value)
        for segment, target in self.problem.segment_targets.items():
            if segments.get(segment, 0.0) + reachable.get(segment, 0.0) + EPS < target:
                return False
        return True

    def _fractional_bound(self, index: int, hours_left: float, cost: float,
                          chosen_set: set[str]) -> float:
        """Fractional-knapsack upper bound over the remaining items (deps ignored)."""
        if hours_left <= 0:
            return 0.0
        items = []
        for imp in self._order[index:]:
            value = self._values.get(imp.id, 0.0)
            if value <= 0:
                continue
            if any(c in chosen_set for c in imp.conflicts):
                continue
            if self.problem.budget_cost is not None:
                cost_left = self.problem.budget_cost - cost
                if imp.cost > cost_left + EPS:
                    continue
            items.append((value / imp.effort_hours if imp.effort_hours > 0 else math.inf,
                          value, imp.effort_hours))
        items.sort(key=lambda t: (-t[0], t[1]))
        total = 0.0
        for _density, value, hours in items:
            if hours <= 0:
                total += value
                continue
            if hours <= hours_left:
                total += value
                hours_left -= hours
            else:
                total += value * (hours_left / hours)
                break
        return total

    # ------------------------------------------------------------ greedy
    def solve_greedy(self) -> Solution:
        """Fast baseline: best value per hour first, then repair mandatory defects."""
        by_id = self.problem.by_id
        chosen: set[str] = set()
        effort = cost = 0.0
        order = sorted(self.problem.improvements,
                       key=lambda i: (-(self._values.get(i.id, 0.0) /
                                        (i.effort_hours if i.effort_hours > 0 else 1e-6)), i.id))
        for imp in order:
            if self._values.get(imp.id, 0.0) <= 0:
                continue
            bundle = self.problem.closure([imp.id]) - chosen
            add_effort = sum(by_id[i].effort_hours for i in bundle)
            add_cost = sum(by_id[i].cost for i in bundle)
            if effort + add_effort > self.problem.budget_hours + EPS:
                continue
            if self.problem.budget_cost is not None and cost + add_cost > self.problem.budget_cost + EPS:
                continue
            if any(by_id[i].conflicts and chosen & set(by_id[i].conflicts) for i in bundle):
                continue
            chosen |= bundle
            effort += add_effort
            cost += add_cost
        # repair: cover anything mandatory that is still open
        for defect in self.problem.mandatory_defects:
            if any(defect in by_id[i].defects for i in chosen):
                continue
            options = []
            for candidate_id in self.problem.coverers(defect):
                bundle = self.problem.closure([candidate_id]) - chosen
                add_effort = sum(by_id[i].effort_hours for i in bundle)
                options.append((add_effort, candidate_id, bundle))
            for add_effort, candidate_id, bundle in sorted(options):
                if effort + add_effort > self.problem.budget_hours + EPS:
                    continue
                chosen |= bundle
                effort += add_effort
                cost += sum(by_id[i].cost for i in bundle)
                break
        solution = evaluate(self.problem, chosen, weights=self.weights, method="greedy")
        solution.proven_optimal = False
        return solution

    # ------------------------------------------------------------ helpers
    def rank(self) -> list[tuple[str, float, float]]:
        """(id, value, value per hour) in descending order of value density."""
        rows = []
        for imp in self.problem.improvements:
            value = self._values.get(imp.id, 0.0)
            rows.append((imp.id, value, value / imp.effort_hours if imp.effort_hours > 0 else math.inf))
        rows.sort(key=lambda r: (-r[2], -r[1], r[0]))
        return rows


def solve(problem: Problem, weights: Weights | None = None, *, exact: bool = True,
          max_nodes: int = 200_000, time_limit_seconds: float | None = None) -> Solution:
    """One-call selection: exact by default, greedy when `exact=False`."""
    solver = SelectionSolver(problem, weights, max_nodes=max_nodes, time_limit_seconds=time_limit_seconds)
    return solver.solve() if exact else solver.solve_greedy()


def verify(problem: Problem, solution: Solution) -> list[str]:
    """Re-check a solution from scratch; returns a list of violations."""
    recomputed = evaluate(problem, solution.selected, weights=None, method="verify")
    problems = list(recomputed.notes)
    if abs(recomputed.effort_hours - solution.effort_hours) > 1e-6:
        problems.append("reported effort does not match the selected items")
    if abs(recomputed.cost - solution.cost) > 1e-6:
        problems.append("reported cost does not match the selected items")
    return problems
