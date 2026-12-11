"""Coverage tracking, untested-path listing and navigation-loop detection.

A `CoverageTracker` is fed during a run (which node was reached, which edge was
traversed, which node a test case exercised, and each agent's page sequence).
`report(graph)` then answers three questions the report needs:

* how much of the product graph was actually reached, per node and edge type;
* which reachable paths nobody walked, and where the first gap is;
* where users (agents) went round in circles, and which cycles are structural.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .algorithms import find_cycles, reachable_from_any, shortest_path
from .graph import BehaviorGraph
from .model import EdgeType, NAVIGATION_EDGES, NodeType

#: Node types that count as goals when looking for untested paths.
GOAL_TYPES: tuple[NodeType, ...] = (NodeType.WORKFLOW, NodeType.FEATURE)


@dataclass
class Loop:
    """A cycle: either present in the graph, or observed in an agent's trace."""

    nodes: list[str]
    kind: str = "structural"          # "structural" (graph) or "observed" (trace)
    repeats: int = 1
    agents: list[str] = field(default_factory=list)
    length: int = 0

    def __post_init__(self) -> None:
        self.length = len(self.nodes)

    @property
    def is_observed(self) -> bool:
        return self.kind == "observed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "nodes": list(self.nodes),
            "length": self.length,
            "repeats": self.repeats,
            "agents": list(self.agents),
        }


@dataclass
class UntestedPath:
    """A path to a goal node that no agent completed."""

    goal: str
    path: list[str]
    reason: str                       # "unvisited_node" or "untraversed_edge"
    gap: str                          # the node or edge that broke the path
    blocked_by: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "goal": self.goal,
            "path": list(self.path),
            "reason": self.reason,
            "gap": self.gap,
            "blocked_by": list(self.blocked_by),
        }


class CoverageTracker:
    """Accumulates what a run actually touched."""

    def __init__(self) -> None:
        self.visited: set[str] = set()
        self.tested: set[str] = set()
        self.traversed: set[tuple[str, str, str]] = set()
        self.traces: dict[str, list[str]] = {}
        self.failures: dict[str, int] = {}

    # -- recording -------------------------------------------------------
    def visit(self, node_id: str) -> None:
        self.visited.add(node_id)

    def test(self, node_id: str) -> None:
        self.tested.add(node_id)
        self.visited.add(node_id)

    def traverse(self, source: str, target: str, edge_type: EdgeType = EdgeType.NAVIGATES_TO) -> None:
        self.traversed.add((source, target, EdgeType(edge_type).value))

    def trace_step(self, agent_id: str, node_id: str) -> None:
        self.traces.setdefault(agent_id, []).append(node_id)
        self.visited.add(node_id)

    def record_failure(self, node_id: str, times: int = 1) -> None:
        self.failures[node_id] = self.failures.get(node_id, 0) + times

    def edge_traversed(self, edge) -> bool:
        return (edge.source, edge.target, edge.type.value) in self.traversed

    # -- bulk ------------------------------------------------------------
    def observe_path(self, agent_id: str, node_ids: Iterable[str]) -> None:
        """Record a whole page sequence, marking each hop as traversed."""
        seq = list(node_ids)
        for i, node_id in enumerate(seq):
            self.trace_step(agent_id, node_id)
            if i:
                self.traverse(seq[i - 1], node_id)
        return None


@dataclass
class CoverageReport:
    """Frozen view of coverage for one graph."""

    node_ratio: float
    edge_ratio: float
    by_node_type: dict[str, dict[str, Any]]
    by_edge_type: dict[str, dict[str, Any]]
    unvisited: list[str]
    untraversed_edges: list[dict[str, str]]
    unvisited_reachable: list[dict[str, Any]]
    untested_paths: list[UntestedPath]
    loops: list[Loop]
    tested: list[str]
    failures: dict[str, int]

    @property
    def total_nodes(self) -> int:
        return sum(v["total"] for v in self.by_node_type.values())

    @property
    def total_edges(self) -> int:
        return sum(v["total"] for v in self.by_edge_type.values())

    def summary(self) -> str:
        parts = [f"{self.node_ratio:.0%} of nodes reached ({self.total_nodes} known)",
                 f"{self.edge_ratio:.0%} of edges traversed ({self.total_edges} known)"]
        if self.untested_paths:
            parts.append(f"{len(self.untested_paths)} untested path(s)")
        observed = [loop for loop in self.loops if loop.is_observed]
        if observed:
            parts.append(f"{len(observed)} navigation loop(s) observed")
        return "; ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_ratio": round(self.node_ratio, 4),
            "edge_ratio": round(self.edge_ratio, 4),
            "summary": self.summary(),
            "by_node_type": self.by_node_type,
            "by_edge_type": self.by_edge_type,
            "unvisited": self.unvisited,
            "untraversed_edges": self.untraversed_edges,
            "unvisited_reachable": self.unvisited_reachable,
            "untested_paths": [p.to_dict() for p in self.untested_paths],
            "loops": [loop.to_dict() for loop in self.loops],
            "tested": self.tested,
            "failures": self.failures,
        }


def _ratio(part: int, whole: int) -> float:
    return 1.0 if whole == 0 else round(part / whole, 4)


def build_report(graph: BehaviorGraph, tracker: CoverageTracker, *,
                 max_paths: int = 25, detect_loops: bool = True,
                 loop_max_length: int = 6) -> CoverageReport:
    """Turn a graph plus a tracker into a coverage report."""
    nodes = graph.nodes()
    edges = graph.edges()
    visited = set(tracker.visited)

    by_node_type: dict[str, dict[str, Any]] = {}
    for ntype in NodeType:
        group = [n for n in nodes if n.type is ntype]
        hit = [n for n in group if n.id in visited]
        by_node_type[ntype.value] = {
            "total": len(group),
            "visited": len(hit),
            "ratio": _ratio(len(hit), len(group)),
        }

    by_edge_type: dict[str, dict[str, Any]] = {}
    for etype in EdgeType:
        group = [e for e in edges if e.type is etype]
        hit = [e for e in group if tracker.edge_traversed(e)]
        by_edge_type[etype.value] = {
            "total": len(group),
            "traversed": len(hit),
            "ratio": _ratio(len(hit), len(group)),
        }

    unvisited = sorted(n.id for n in nodes if n.id not in visited)
    untraversed = [{"source": e.source, "target": e.target, "type": e.type.value}
                   for e in edges if not tracker.edge_traversed(e)]

    adj = graph.navigation_adjacency()
    entries = graph.entry_pages() or [n.id for n in graph.nodes(NodeType.PAGE)][:1]
    distances = reachable_from_any(adj, entries) if entries else {}
    unvisited_reachable = [
        {"node": nid, "hops": distances[nid], "type": graph.require(nid).type.value}
        for nid in sorted(unvisited, key=lambda n: (distances.get(n, 999), n))
        if nid in distances
    ]

    paths = _untested_paths(graph, tracker, adj, entries, max_paths)
    loops = _loops(graph, tracker, adj, loop_max_length) if detect_loops else []

    return CoverageReport(
        node_ratio=_ratio(len([n for n in nodes if n.id in visited]), len(nodes)),
        edge_ratio=_ratio(len([e for e in edges if tracker.edge_traversed(e)]), len(edges)),
        by_node_type=by_node_type,
        by_edge_type=by_edge_type,
        unvisited=unvisited,
        untraversed_edges=untraversed,
        unvisited_reachable=unvisited_reachable,
        untested_paths=paths,
        loops=loops,
        tested=sorted(tracker.tested),
        failures=dict(sorted(tracker.failures.items())),
    )


def _untested_paths(graph: BehaviorGraph, tracker: CoverageTracker, adj: dict[str, list[str]],
                    entries: list[str], max_paths: int) -> list[UntestedPath]:
    goals = [n.id for n in graph.nodes() if n.type in GOAL_TYPES]
    out: list[UntestedPath] = []
    for goal in goals:
        if goal in tracker.visited and goal in tracker.tested:
            continue
        path: list[str] = []
        for entry in entries:
            path = shortest_path(adj, entry, goal)
            if path:
                break
        if not path:
            blocked = sorted({e.source for e in graph.in_edges(goal, [EdgeType.BLOCKS])})
            out.append(UntestedPath(goal=goal, path=[], reason="unreachable", gap=goal,
                                    blocked_by=blocked))
            continue
        gap, reason = "", ""
        for i, node_id in enumerate(path):
            if node_id not in tracker.visited:
                gap, reason = node_id, "unvisited_node"
                break
            if i and not _hop_traversed(graph, tracker, path[i - 1], node_id):
                gap = f"{path[i - 1]} -> {node_id}"
                reason = "untraversed_edge"
                break
        if not reason:
            reason, gap = "not_tested", goal
        blockers = set()
        for node_id in path or [goal]:
            blockers.update(e.source for e in graph.in_edges(node_id, [EdgeType.BLOCKS]))
        blocked = sorted(blockers)
        out.append(UntestedPath(goal=goal, path=path, reason=reason, gap=gap, blocked_by=blocked))
    out.sort(key=lambda p: (len(p.path), p.goal))
    return out[:max_paths]


def _hop_traversed(graph: BehaviorGraph, tracker: CoverageTracker, source: str, target: str) -> bool:
    """True when any navigation-type edge between two nodes was actually walked."""
    return any(tracker.edge_traversed(e) for e in graph.out_edges(source, NAVIGATION_EDGES)
               if e.target == target)


def _loops(graph: BehaviorGraph, tracker: CoverageTracker, adj: dict[str, list[str]],
           max_length: int) -> list[Loop]:
    structural = [Loop(nodes=cycle, kind="structural", repeats=1, length=len(cycle))
                  for cycle in find_cycles(adj, max_length=max_length, limit=50)]
    observed: dict[tuple[str, ...], Loop] = {}
    for agent_id, trace in sorted(tracker.traces.items()):
        positions: dict[str, list[int]] = {}
        for i, node_id in enumerate(trace):
            positions.setdefault(node_id, []).append(i)
        for node_id, idxs in positions.items():
            if len(idxs) < 2:
                continue
            for a, b in zip(idxs, idxs[1:]):
                window = tuple(trace[a:b])
                if len(window) < 1:
                    continue
                key = window
                if key in observed:
                    observed[key].repeats += 1
                    if agent_id not in observed[key].agents:
                        observed[key].agents.append(agent_id)
                else:
                    observed[key] = Loop(nodes=list(window), kind="observed", repeats=1,
                                         agents=[agent_id], length=len(window))
    combined = sorted(observed.values(), key=lambda loop: (-loop.repeats, loop.length)) + structural
    return combined
