# ai_engine/optimize - what to fix first, under a real budget

Given candidate improvements (effort, money, impact, defects fixed, segments
helped, dependencies, conflicts) and a budget in engineering hours, this package
returns a plan, several Pareto alternatives and a sensitivity analysis. It is a
constrained selection problem, not a chat completion: the numbers are inputs and
the decision is reproducible.

The implementation is pure Python. OR-Tools CP-SAT is optional (`ortools_backend.py`)
and is used only to cross-check the optimum when it is installed.

## Problem

```python
from ai_engine.optimize import Improvement, Problem, Weights, solve

problem = Problem(
    improvements=[
        Improvement(id="cart-total", title="Show the total before checkout",
                    effort_hours=6, impact=0.5, defects=("D-104",),
                    segment_impact={"price-sensitive": 0.8}, risk=0.1),
        Improvement(id="checkout-copy", title="Rewrite the payment error copy",
                    effort_hours=2, impact=0.2, defects=("D-107",), risk=0.05),
        Improvement(id="aria-labels", title="Label every form field",
                    effort_hours=10, impact=0.35, segment_impact={"screen-reader": 0.9},
                    dependencies=("checkout-copy",), risk=0.2),
    ],
    budget_hours=12,
    budget_cost=None,
    mandatory_defects=("D-104",),          # must be covered by the plan
    segment_targets={"screen-reader": 0.5},# optional floors per segment
    weights=Weights(impact=1.0, segment=0.5, effort=0.2, risk=0.3),
)
solution = solve(problem)
print(solution.selected, solution.effort_hours, solution.proven_optimal)
```

Value of one improvement (linear, so it can be explained line by line):

```
value = w_impact * impact
      + w_segment * mean(segment impacts)
      - w_effort * (effort_hours / budget_hours)
      - w_risk * risk * impact
```

## Constraints enforced

| Constraint | Behaviour |
| --- | --- |
| hour budget | hard cap |
| money budget | hard cap when `budget_cost` is set |
| dependencies | closure: a dependency is always selected with its dependent |
| conflicts | a pair of conflicting improvements is never selected together |
| mandatory defects | at least one selected improvement must fix each; a defect no candidate can fix is rejected at problem build time |
| segment floors | `segment_targets` must be met by the selection |

`evaluate(problem, ids)` scores any hand-picked set and lists every violation,
which is also how the solver's own answers are checked (`verify()`).

## Solver

`SelectionSolver` is branch and bound over the dependency DAG: items are ordered
dependencies-first, each is tried included then excluded, and three prunes cut
branches - a fractional-knapsack upper bound on remaining value, mandatory-defect
coverage that can no longer be completed, and segment floors that can no longer
be reached. It reports `proven_optimal=True` only when the search finished;
under `max_nodes` / `time_limit_seconds` it returns the best set found plus the
bound it was still chasing, and says so.

`solve(problem, exact=False)` runs the greedy baseline (best value per hour,
then a repair pass that covers any open mandatory defect) - useful as a floor
to compare against.

## Alternatives

* `pareto_front(problem)` - epsilon-constraint sweep: solve impact-only at
  increasing effort caps, keep the non-dominated (effort, impact) plans. This is
  the "what do I get for another 20 hours?" table.
* `alternatives(problem)` - named weight scenarios (`impact-first`, `balanced`,
  `speed-first`, `risk-averse`, `segment-focus`), then the non-dominated set over
  impact (max), effort (min) and risk (min).
* `compare(points)` - one row per plan plus the items unique to it.

## Sensitivity

`one_at_a_time(problem)` moves each weight by -50%, -25%, +25%, +50% and
re-solves. `weight_sweep(problem, "effort", [0.1, 0.5, 2.0])` pushes one weight
across a range. Both return a `SensitivityReport` with per-item selection
frequency, `robust` items (selected in >= 80% of scenarios), `fragile` items
(weight-dependent, i.e. a judgement call) and `never` items, plus the sweeps
that actually changed the plan.

## Reporting

`report_block(problem, solution, points, sensitivity)` returns a plain dict for
the report engine; `render_plan` / `render_all` give the text version.

## Tests

`tests/test_optimize_solver.py`, `test_optimize_pareto.py`. Run from
`ugentix-backend/`: `python -m pytest -q tests/test_optimize_*.py`.
The OR-Tools cross-check runs only when ortools is importable and is skipped
otherwise.
