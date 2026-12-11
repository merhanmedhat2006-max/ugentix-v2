"""Graph-based prioritisation: which node is worth exploring or testing next.

The score is deliberately explicit and additive in log space, so a report can
say *why* something was ranked first instead of showing a bare number. Every
factor is inspectable in `Candidate.factors`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Iterable

from .coverage import CoverageTracker
from .graph import BehaviorGraph
from .model import EdgeType, NodeType

#: How much a node type matters when deciding where to spend the next step.
DEFAULT_TYPE_WEIGHTS: dict[NodeType, float] = {
    NodeType.WORKFLOW: 1.0,
    NodeType.FEATURE: 0.9,
    NodeType.ERROR: 0.85,
    NodeType.PAGE: 0.7,
    NodeType.STATE: 0.6,
    NodeType.API_ENDPOINT: 0.55,
    NodeType.COMPONENT: 0.45,
    NodeType.ACTION: 0.4,
    NodeType.TEST_CASE: 0.3,
    NodeType.PERSONA: 0.2,
}

NOVELTY = {"unvisited": 1.0, "untested": 0.6, "tested": 0.1}


@dataclass
class Candidate:
    """One ranked suggestion for the next step."""

    node: str
    node_type: str
    score: float
    factors: dict[str, float] = field(default_factory=dict)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "node": self.node,
            "type": self.node_type,
            "score": round(self.score, 4),
            "reason": self.reason,
            "factors": {k: round(v, 4) for k, v in self.factors.items()},
        }


def _novelty(node_id: str, tracker: CoverageTracker) -> tuple[str, float]:
    if node_id not in tracker.visited:
        return "unvisited", NOVELTY["unvisited"]
    if node_id not in tracker.tested:
        return "untested", NOVELTY["untested"]
    return "tested", NOVELTY["tested"]


def _persona_weight(graph: BehaviorGraph, persona_id: str, weights: dict[str, float]) -> float:
    """Look a persona up by node id, label or bare name; 0 when it is not weighted."""
    node = graph.get(persona_id)
    keys = [persona_id, persona_id.split(":", 1)[-1], node.label if node else ""]
    return max((float(weights.get(key, 0.0)) for key in keys if key), default=0.0)


def _reason(node: NodeType, state: str, error_pressure: float, personas: list[str],
            blocked: int) -> str:
    bits = [f"{state} {node.value.replace('_', ' ')}"]
    if error_pressure >= 1:
        bits.append("a known failure points here")
    if personas:
        bits.append("friction already recorded for " + ", ".join(personas[:3]))
    if blocked:
        bits.append(f"{blocked} blocker(s)")
    return "; ".join(bits)


def rank_candidates(graph: BehaviorGraph, tracker: CoverageTracker, *,
                    type_weights: dict[NodeType, float] | None = None,
                    persona_weights: dict[str, float] | None = None,
                    top_n: int = 10, include_tested: bool = False) -> list[Candidate]:
    """Rank nodes by how much the next step would learn.

    score = type_weight * novelty * proximity * (1 + 0.3 * centrality)
            * (1 + 0.5 * error_pressure) * (1 + persona_affinity)
    """
    weights = {**DEFAULT_TYPE_WEIGHTS, **(type_weights or {})}
    adj = graph.navigation_adjacency()
    entries = graph.entry_pages() or [n.id for n in graph.nodes(NodeType.PAGE)][:1]
    distances: dict[str, int] = {}
    for entry in entries:
        from .algorithms import bfs  # local import keeps module import cheap

        for nid, depth in bfs(adj, entry).items():
            if nid not in distances or depth < distances[nid]:
                distances[nid] = depth

    persona_weights = persona_weights or {}
    candidates: list[Candidate] = []
    for node in graph.nodes():
        state, novelty = _novelty(node.id, tracker)
        if state == "tested" and not include_tested:
            continue
        type_weight = float(weights.get(node.type, 0.3))
        depth = distances.get(node.id)
        proximity = 1.0 if depth is None else 1.0 / (1.0 + depth)
        centrality = 1.0 + 0.3 * math.log1p(graph.in_degree(node.id))
        failures = graph.in_edges(node.id, [EdgeType.FAILS_AT, EdgeType.BLOCKS])
        produced = [e for e in graph.out_edges(node.id, [EdgeType.TRIGGERS, EdgeType.FAILS_AT])
                    if graph.require(e.target).type is NodeType.ERROR]
        error_pressure = 1.0 + 0.5 * (len(failures) + len(produced))
        persona_ids = sorted({e.target for e in graph.out_edges(node.id, [EdgeType.AFFECTS])
                              if graph.require(e.target).type is NodeType.PERSONA})
        personas = [graph.require(pid).label for pid in persona_ids]
        affinity = 1.0 + sum(_persona_weight(graph, pid, persona_weights) for pid in persona_ids)
        blockers = len([e for e in graph.in_edges(node.id, [EdgeType.BLOCKS])])
        history = 1.0 + 0.25 * min(tracker.failures.get(node.id, 0), 4)

        score = type_weight * novelty * proximity * centrality * error_pressure * affinity * history
        candidates.append(Candidate(
            node=node.id,
            node_type=node.type.value,
            score=score,
            factors={
                "type_weight": type_weight,
                "novelty": novelty,
                "proximity": proximity,
                "centrality": centrality,
                "error_pressure": error_pressure,
                "persona_affinity": affinity,
                "failure_history": history,
            },
            reason=_reason(node.type, state, error_pressure, personas, blockers),
        ))
    candidates.sort(key=lambda c: (-c.score, c.node))
    return candidates[:top_n]


def next_target(graph: BehaviorGraph, tracker: CoverageTracker, **kwargs: Any) -> Candidate | None:
    """The single best next place to explore, or None when nothing is left."""
    ranked = rank_candidates(graph, tracker, top_n=1, **kwargs)
    return ranked[0] if ranked else None


def explain(ranked: Iterable[Candidate]) -> str:
    """Short text listing the ranked suggestions, for the report or a log."""
    lines = []
    for i, cand in enumerate(ranked, 1):
        lines.append(f"{i}. {cand.node} (score {cand.score:.2f}) - {cand.reason}")
    return "\n".join(lines) or "nothing left to explore"
