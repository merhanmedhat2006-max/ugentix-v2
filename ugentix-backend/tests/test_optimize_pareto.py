"""Pareto alternatives, sensitivity analysis and the report text."""
import pytest

from ai_engine.optimize import (
    Improvement,
    ParetoPoint,
    Problem,
    SelectionError,
    Weights,
    alternatives,
    compare,
    default_budget_levels,
    dominates,
    flip_points,
    non_dominated,
    one_at_a_time,
    pareto_front,
    render_all,
    render_plan,
    report_block,
    scenario_report,
    solve,
    weight_sweep,
)
from ai_engine.optimize.pareto import SCENARIOS


def plan_problem():
    return Problem(
        improvements=[
            Improvement(id="total", title="Show the total before checkout", effort_hours=6,
                        impact=0.55, defects=("D-104",), segment_impact={"price": 0.8}, risk=0.1),
            Improvement(id="copy", title="Rewrite the payment error copy", effort_hours=2,
                        impact=0.2, defects=("D-107",), risk=0.05),
            Improvement(id="labels", title="Label every form field", effort_hours=10,
                        impact=0.35, segment_impact={"screen-reader": 0.9},
                        dependencies=("copy",), risk=0.2),
            Improvement(id="speed", title="Compress product images", effort_hours=3,
                        impact=0.25, segment_impact={"price": 0.2, "screen-reader": 0.1}),
            Improvement(id="search", title="Add search suggestions", effort_hours=8,
                        impact=0.3, segment_impact={"price": 0.3}, risk=0.3),
        ],
        budget_hours=14,
        mandatory_defects=("D-104",),
        weights=Weights(impact=1.0, segment=0.5, effort=0.2, risk=0.3),
        name="demo",
    )


class TestDominance:
    def test_dominates_requires_no_worse_and_better_somewhere(self):
        better = ParetoPoint("a", effort_hours=4, impact=0.5, risk=0.1, cost=0, value=1, selected=["a"])
        worse = ParetoPoint("b", effort_hours=6, impact=0.5, risk=0.1, cost=0, value=1, selected=["b"])
        equal = ParetoPoint("c", effort_hours=4, impact=0.5, risk=0.1, cost=0, value=1, selected=["c"])
        assert dominates(better, worse)
        assert not dominates(better, equal)
        assert not dominates(worse, better)

    def test_non_dominated_keeps_the_front(self):
        points = [
            ParetoPoint("cheap", effort_hours=2, impact=0.2, risk=0.1, cost=0, value=1, selected=["a"]),
            ParetoPoint("mid", effort_hours=6, impact=0.6, risk=0.1, cost=0, value=2, selected=["b"]),
            ParetoPoint("wasteful", effort_hours=9, impact=0.3, risk=0.4, cost=0, value=0, selected=["c"]),
        ]
        front = non_dominated(points)
        labels = [p.label for p in front]
        assert "wasteful" not in labels
        assert labels == ["cheap", "mid"]


class TestParetoFront:
    def test_front_is_monotone_and_non_dominated(self):
        problem = plan_problem()
        front = pareto_front(problem)
        assert front
        impacts = [p.impact for p in front]
        assert impacts == sorted(impacts)
        for point in front:
            assert point.effort_hours <= problem.budget_hours + 1e-9
        assert non_dominated(front) == front

    def test_without_mandatory_defects_the_front_starts_at_zero_hours(self):
        problem = plan_problem()
        relaxed = Problem(improvements=problem.improvements, budget_hours=problem.budget_hours,
                          weights=problem.weights)
        front = pareto_front(relaxed)
        assert front[0].effort_hours == 0
        assert front[0].selected == []

    def test_with_mandatory_defects_no_plan_is_cheaper_than_the_fix(self):
        problem = plan_problem()
        front = pareto_front(problem)
        assert front[0].effort_hours >= 6
        assert all("D-104" in {d for i in point.selected for d in problem.by_id[i].defects}
                   for point in front)

    def test_budget_levels_stay_within_budget(self):
        problem = plan_problem()
        levels = default_budget_levels(problem)
        assert levels[0] == 0.0
        assert max(levels) <= problem.budget_hours
        assert levels == sorted(levels)

    def test_a_cap_that_cannot_cover_mandatory_defects_yields_no_plan(self):
        problem = plan_problem()
        front = pareto_front(problem, levels=[0.0, 1.0])
        assert front == []


class TestAlternatives:
    def test_scenarios_produce_a_non_dominated_set(self):
        points = alternatives(plan_problem())
        assert points
        assert non_dominated(points) == points
        assert all(p.label in SCENARIOS for p in points)

    def test_compare_lists_what_makes_each_plan_different(self):
        rows = compare(alternatives(plan_problem()))
        assert rows
        assert {"label", "effort_hours", "impact", "risk", "items", "unique_to_this_plan"} <= set(rows[0])


class TestSensitivity:
    def test_one_at_a_time_covers_every_axis_and_delta(self):
        report = one_at_a_time(plan_problem())
        assert len(report.points) == 4 * 4
        assert {p.axis for p in report.points} == {"impact", "segment", "effort", "risk"}

    def test_frequencies_are_fractions_and_partition_the_items(self):
        problem = plan_problem()
        report = one_at_a_time(problem)
        assert all(0.0 <= value <= 1.0 for value in report.frequency.values())
        assert set(report.robust) | set(report.fragile) | set(report.never) == set(report.frequency)
        assert set(report.robust) & set(report.fragile) == set()

    def test_the_mandatory_item_is_stable(self):
        report = one_at_a_time(plan_problem())
        assert "total" in report.robust

    def test_summary_mentions_the_baseline_size(self):
        report = one_at_a_time(plan_problem())
        assert "item(s) in the baseline plan" in report.summary()

    def test_weight_sweep_on_one_axis(self):
        points = weight_sweep(plan_problem(), "effort", [0.05, 0.2, 2.0])
        assert len(points) == 3
        assert all(p.axis == "effort" for p in points)
        with pytest.raises(ValueError):
            weight_sweep(plan_problem(), "nonsense", [1.0])

    def test_scenario_report_and_flip_points(self):
        report = scenario_report(plan_problem(), SCENARIOS)
        assert len(report.points) == len(SCENARIOS)
        flips = flip_points(report)
        assert all({"label", "entered", "left"} <= set(row) for row in flips)
        assert isinstance(report.to_dict()["frequency"], dict)


class TestRendering:
    def test_plan_text_names_the_items_and_the_budget(self):
        problem = plan_problem()
        solution = solve(problem)
        text = render_plan(problem, solution)
        assert problem.by_id[solution.selected[0]].label in text
        assert "of 14h" in text
        assert "D-104" in text

    def test_empty_plan_explains_itself(self):
        problem = Problem(improvements=[Improvement(id="a", effort_hours=9, impact=0.4)],
                          budget_hours=1)
        text = render_plan(problem, solve(problem))
        assert "No improvements selected" in text

    def test_render_all_combines_every_section(self):
        problem = plan_problem()
        text = render_all(problem, solve(problem), alternatives(problem), one_at_a_time(problem))
        assert "Alternatives" in text
        assert "Sensitivity" in text

    def test_report_block_is_plain_data(self):
        problem = plan_problem()
        solution = solve(problem)
        block = report_block(problem, solution, alternatives(problem), one_at_a_time(problem))
        assert block["plan"]["selected"] == solution.selected
        assert len(block["items"]) == len(solution.selected)
        assert block["sensitivity"]["baseline"]["selected"] == solution.selected
        assert block["alternatives"]

    def test_invalid_weights_are_rejected(self):
        with pytest.raises(SelectionError):
            Weights(impact=0, segment=0, effort=0, risk=0).normalised()
