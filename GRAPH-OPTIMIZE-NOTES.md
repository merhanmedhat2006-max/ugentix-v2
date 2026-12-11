# UGENTIX increment 2 - behaviour graph + improvement optimiser

Two new self-contained packages under `ugentix-backend/ai_engine/`, plus their tests.
**No existing file in the repo is modified.** `requirements.txt` is untouched: both
packages run on what the repo already installs.

## Install

Copy these into the repo, keeping the paths:

```
ugentix-backend/ai_engine/graph/            (8 modules + README)
ugentix-backend/ai_engine/optimize/         (8 modules + README)
ugentix-backend/tests/test_graph_*.py       (5 files)
ugentix-backend/tests/test_optimize_*.py    (2 files)
```

Then, from `ugentix-backend/`:

```bash
python -m pytest -q tests/test_graph_*.py tests/test_optimize_*.py   # 118 tests
python -m pytest -q                                                  # whole repo: 176 tests
```

## Optional dependencies

* `networkx` - only for `BehaviorGraph.to_networkx()` / `from_networkx()`. Every
  algorithm in the package (reachability, Tarjan SCC, bounded cycle search) is
  in-repo, so nothing breaks without it.
* `ortools` - only for `optimize/ortools_backend.py`, which is a cross-check of
  the pure-Python exact solver. Without it, `available()` returns False and the
  cross-check test skips; the pure solver is the real implementation.

## Wiring it in (not done here, by design)

The builder accepts the engine's existing records, so the integration is small:

```python
from ai_engine.graph import GraphBuilder, build_report, SnapshotStore

builder = GraphBuilder(name=target_url)
# inside RealEngine.run, next to tracker.record(...):
builder.step(step)                      # Step dataclass or a plain dict
# after detector.analyze(...):
for finding in findings:
    builder.finding(finding)

report = build_report(builder.graph, builder.tracker)
```

`graph/README.md` and `optimize/README.md` document the full surface.
