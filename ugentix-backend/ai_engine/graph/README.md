# ai_engine/graph - product behaviour graph

Builds a typed graph of what a site is made of while the agents explore it, then
answers the questions the report needs: what was reached, what was never
walked, where users went in circles, and where to look next.

No new dependency. `networkx` is optional: `BehaviorGraph.to_networkx()` exports
when it is installed, and every algorithm here (reachability, Tarjan SCC,
bounded cycle search) is in-repo so the package works without it.

## Node and edge vocabulary

| Node type | Meaning |
| --- | --- |
| `page` | one URL (fragment, default port, trailing slash and query order normalised) |
| `component` | a control or form on a page (a button, a field, a form) |
| `feature` | a product capability ("checkout", "password reset") |
| `action` | what an agent did (`action:click:add-to-cart`) |
| `state` | a page state reached after an action (`after-submit`) |
| `workflow` | a multi-step goal ("create an account") |
| `api_endpoint` | `GET /api/cart` |
| `error` | a detected defect or a failed navigation (`error:broken-link`) |
| `test_case` | a case that exercised something |
| `persona` | a simulated user segment |

| Edge type | Meaning |
| --- | --- |
| `navigates_to` | a move from one page/action/state to a page |
| `triggers` | an action/state/page produces a state, error, endpoint or workflow |
| `depends_on` | feature/workflow/state needs a page, component, endpoint or another feature |
| `fails_at` | an action or page produced an error |
| `blocks` | an error stops an action, page, state or workflow |
| `affects` | an error/page/feature hits a persona or feature |
| `requires` | an action or workflow needs a component, state or endpoint |
| `tested_by` | a page/action/feature/workflow is covered by a test case |

`EDGE_RULES` in `model.py` lists the allowed (source type, target type) pairs
per edge type; an illegal pair raises `InvalidEdge` instead of building a graph
the analysis cannot read.

## Use

```python
from ai_engine.graph import GraphBuilder, build_report, rank_candidates, SnapshotStore

builder = GraphBuilder(name="acme-store").build(steps, findings, goals=["checkout"])
report = build_report(builder.graph, builder.tracker)
print(report.summary())                       # 62% of nodes reached; 3 untested path(s)
for path in report.untested_paths[:5]:
    print(path.goal, path.reason, path.gap)
print(rank_candidates(builder.graph, builder.tracker, top_n=3)[0].reason)

Snapshots = SnapshotStore("./snapshots")
snap = Snapshots.save(builder.graph, label="run 12", coverage=report.to_dict())
```

`GraphBuilder.step()` takes the engine's existing `Step` dataclass (or an
equivalent dict), so wiring it into `RealEngine.run` is one call per recorded
step. `graph_from_run(steps, findings, goals)` does the whole pass at once.

## Coverage, untested paths, loops

* `CoverageTracker` records visits, traversed edges, tested nodes, per-agent
  page traces and failure counts.
* `build_report()` returns per-type coverage ratios, reachable-but-unvisited
  nodes ordered by distance from an entry page, untested paths to every
  workflow/feature goal (with the first gap: `unvisited_node`,
  `untraversed_edge` or `not_tested`, plus any error that `blocks` it), and
  loops - `observed` loops from an agent's trace (with repeat counts and which
  agents) and `structural` cycles in the navigation graph.

## Prioritisation

`rank_candidates()` scores every unvisited/untested node:

```
score = type_weight * novelty * proximity * (1 + 0.3*log1p(indegree))
        * (1 + 0.5*error_pressure) * (1 + persona_affinity) * failure_history
```

`type_weight` says workflows and features matter more than scroll actions,
`novelty` prefers never-visited over visited-but-untested, `proximity` uses hops
from an entry page, and errors/personas pull attention to known pain. Every
factor is returned in `Candidate.factors` and a `reason` string, so the report
can justify the ranking instead of showing a number.

## Snapshots

`snapshot()` returns JSON with `schema`, a content `version` (sha256 of the
normalised nodes/edges), `created_at`, stats and coverage. `diff_snapshots()`
reports added/removed nodes and edges, edges seen more often, and coverage
deltas; `SnapshotStore` keeps a directory of them and gives you
`diff_last_two()` - which is what "did the site change between runs?" needs.

## Tests

`tests/test_graph_model.py`, `test_graph_coverage.py`, `test_graph_snapshot.py`,
`test_graph_ingest.py`. Run from `ugentix-backend/`: `python -m pytest -q tests/test_graph_*.py`.
