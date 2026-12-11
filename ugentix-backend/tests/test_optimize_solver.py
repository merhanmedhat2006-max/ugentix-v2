"""Selection solver: constraints, optimality against brute force, honesty about caps."""
import itertools
import random

import pytest

from ai_engine.optimize import (
    Improvement,
    Problem,
    SelectionError,
    SelectionSolver,
    Weights,
    evaluate,
    solve,
    verify,
)


def small_problem(**kwargs):
    improvements = [
        Improvement(id="a", title="A", effort_hours=4, impact=0.6, defects=("D1",),
                    segment_impact={"price": 0.5}),
        Improvement(id="b", title="B", effort_hours=3, impact=0.3, defects=("D2",)),
        Improvement(id="c", title="C", effort_hours=2, impact=0.25, segment_impact={"trust": 0.6}),
        Improvement(id="d", title="D", effort_hours=8, impact=0.9, defects=("D3",),
                    segment_impact={"price": 0.4, "trust": 0.2}),
    ]
    kwargs.setdefault("budget_hours", 10)
    return Problem(improvements=improvements, **kwargs)


def brute_force_best(problem):
    ids = [imp.id for imp in problem.improvements]
    best = None
    for size in range(len(ids) + 1):
        for combo in itertools.combinations(ids, size):
            solution = evaluate(problem, combo)
            if not solution.feasible:
                continue
            if best is None or solution.value > best.value + 1e-9:
                best = solution
    return best


class TestBasics:
    def test_empty_problem_is_feasible_and_empty(self):
        solution = solve(Problem(improvements=[], budget_hours=5))
        assert solution.selected == []
        assert solution.feasible
        assert solution.proven_optimal

    def test_picks_the_best_value_under_the_budget(self):
        problem = small_problem()
        solution = solve(problem)
        assert solution.feasible
        assert solution.effort_hours <= problem.budget_hours
        assert solution.selected == brute_force_best(problem).selected

    def test_reports_proven_optimal_and_matching_bound(self):
        solution = solve(small_problem())
        assert solution.proven_optimal is True
        assert solution.bound == pytest.approx(solution.value)

    def test_zero_budget_selects_nothing(self):
        problem = small_problem(budget_hours=0)
        solution = solve(problem)
        assert solution.selected == []
        assert solution.feasible

    def test_node_cap_is_reported_not_hidden(self):
        rng = random.Random(7)
        improvements = [
            Improvement(id=f"i{n}", effort_hours=rng.randint(1, 9), impact=round(rng.random(), 3))
            for n in range(28)
        ]
        problem = Problem(improvements=improvements, budget_hours=45)
        capped = SelectionSolver(problem, max_nodes=5).solve()
        assert capped.proven_optimal is False
        assert any("stopped after" in note for note in capped.notes)


class TestConstraints:
    def test_dependency_is_always_selected_with_its_dependent(self):
        problem = Problem(
            improvements=[
                Improvement(id="ui", effort_hours=5, impact=0.8, dependencies=("api",)),
                Improvement(id="api", effort_hours=2, impact=0.1),
                Improvement(id="filler", effort_hours=3, impact=0.2),
            ],
            budget_hours=7,
        )
        solution = solve(problem)
        assert "ui" in solution.selected
        assert "api" in solution.selected

    def test_a_dependent_that_does_not_fit_with_its_dependency_is_dropped(self):
        problem = Problem(
            improvements=[
                Improvement(id="big", effort_hours=5, impact=1.0, dependencies=("dep",)),
                Improvement(id="dep", effort_hours=5, impact=0.1),
            ],
            budget_hours=7,
        )
        assert solve(problem).selected == []

    def test_conflicts_are_never_selected_together(self):
        problem = Problem(
            improvements=[
                Improvement(id="left", effort_hours=4, impact=0.6, conflicts=("right",)),
                Improvement(id="right", effort_hours=4, impact=0.55, conflicts=("left",)),
            ],
            budget_hours=8,
        )
        solution = solve(problem)
        assert len(solution.selected) == 1
        assert problem.conflicts_in(solution.selected) == []

    def test_money_budget_is_respected(self):
        problem = Problem(
            improvements=[
                Improvement(id="cheap", effort_hours=2, impact=0.3, cost=10),
                Improvement(id="pricey", effort_hours=2, impact=0.9, cost=500),
            ],
            budget_hours=10,
            budget_cost=50,
        )
        solution = solve(problem)
        assert solution.selected == ["cheap"]
        assert solution.cost <= 50

    def test_mandatory_defects_are_covered_even_when_they_cost_value(self):
        problem = Problem(
            improvements=[
                Improvement(id="shiney", effort_hours=4, impact=0.9),
                Improvement(id="bugfix", effort_hours=4, impact=0.05, defects=("D9",)),
            ],
            budget_hours=8,
            mandatory_defects=("D9",),
        )
        solution = solve(problem)
        assert "bugfix" in solution.selected
        assert solution.uncovered_mandatory == []

    def test_segment_floors_are_met(self):
        problem = Problem(
            improvements=[
                Improvement(id="broad", effort_hours=3, impact=0.5, segment_impact={"trust": 0.2}),
                Improvement(id="trust", effort_hours=6, impact=0.3, segment_impact={"trust": 0.9}),
            ],
            budget_hours=9,
            segment_targets={"trust": 0.8},
        )
        solution = solve(problem)
        assert "trust" in solution.selected
        assert solution.segments["trust"] >= 0.8

    def test_an_impossible_problem_is_rejected_at_build_time(self):
        with pytest.raises(SelectionError):
            Problem(improvements=[Improvement(id="a", effort_hours=1, impact=0.1)],
                    budget_hours=5, mandatory_defects=("D-missing",))

    def test_unknown_dependency_and_cycles_are_rejected(self):
        with pytest.raises(SelectionError):
            Problem(improvements=[Improvement(id="a", dependencies=("ghost",))], budget_hours=5)
        with pytest.raises(SelectionError):
            Problem(improvements=[Improvement(id="a", dependencies=("b",)),
                                  Improvement(id="b", dependencies=("a",))], budget_hours=5)

    def test_duplicate_ids_are_rejected(self):
        with pytest.raises(SelectionError):
            Problem(improvements=[Improvement(id="a"), Improvement(id="a")], budget_hours=1)

    def test_negative_numbers_are_rejected(self):
        with pytest.raises(SelectionError):
            Improvement(id="a", effort_hours=-1)


class TestEvaluation:
    def test_evaluate_flags_every_violation(self):
        problem = Problem(
            improvements=[Improvement(id="a", effort_hours=8, impact=0.5),
                          Improvement(id="b", effort_hours=8, impact=0.4, dependencies=("a",))],
            budget_hours=10,
        )
        bad = evaluate(problem, ["a", "b"])
        assert bad.feasible is False
        assert any("hour budget" in note for note in bad.notes)

    def test_missing_dependency_is_flagged(self):
        problem = Problem(improvements=[Improvement(id="a", effort_hours=1, dependencies=("b",)),
                                        Improvement(id="b", effort_hours=1)], budget_hours=5)
        result = evaluate(problem, ["a"])
        assert result.feasible is False
        assert any("missing dependencies" in note for note in result.notes)

    def test_verify_matches_the_solver(self):
        problem = small_problem()
        solution = solve(problem)
        assert verify(problem, solution) == []

    def test_value_uses_the_weights(self):
        imp = Improvement(id="a", effort_hours=5, impact=0.5, risk=0.4)
        problem = Problem(improvements=[imp], budget_hours=10,
                          weights=Weights(impact=1.0, segment=0.0, effort=0.0, risk=0.0))
        assert problem.value(imp) == pytest.approx(0.5)
        risky = Problem(improvements=[imp], budget_hours=10,
                        weights=Weights(impact=1.0, segment=0.0, effort=0.0, risk=1.0))
        # impact=1 and risk=1 normalise to 0.5 each: 0.5*0.5 - 0.5*(0.4*0.5)
        assert risky.value(imp) == pytest.approx(0.15)


class TestOptimalityAgainstBruteForce:
    @pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
    def test_matches_brute_force_on_random_small_instances(self, seed):
        rng = random.Random(seed)
        improvements = []
        for n in range(8):
            improvements.append(Improvement(
                id=f"i{n}",
                effort_hours=rng.choice([1, 2, 3, 4, 5, 6]),
                impact=round(rng.uniform(0.05, 0.9), 3),
                risk=round(rng.uniform(0.0, 0.4), 2),
                segment_impact={"s1": round(rng.uniform(0, 0.6), 2)} if n % 2 else {},
            ))
        problem = Problem(improvements=improvements, budget_hours=12)
        exact = solve(problem)
        reference = brute_force_best(problem)
        assert exact.value == pytest.approx(reference.value, abs=1e-6)

    def test_greedy_never_beats_exact(self):
        problem = small_problem()
        exact = solve(problem)
        greedy = solve(problem, exact=False)
        assert greedy.feasible
        assert greedy.value <= exact.value + 1e-9

    def test_ortools_agrees_when_installed(self):
        backend = pytest.importorskip("ai_engine.optimize.ortools_backend")
        if not backend.available():
            pytest.skip("ortools not installed")
        result = backend.compare_with_pure(small_problem())
        assert result["agree"], result
