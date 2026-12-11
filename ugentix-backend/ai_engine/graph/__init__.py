"""UGENTIX product behaviour graph.

Public surface:

    from ai_engine.graph import BehaviorGraph, GraphBuilder, build_report, rank_candidates

A graph is built during (or after) a simulation run, snapshot-ted for
versioning, and queried for coverage, untested paths, loops and the next place
worth exploring. Nothing here calls a model or a browser.
"""
from __future__ import annotations

from .algorithms import bfs, find_cycles, reachable, reachable_from_any, shortest_path, tarjan_scc
from .coverage import CoverageReport, CoverageTracker, Loop, UntestedPath, build_report
from .graph import BehaviorGraph, merge_graphs
from .ingest import GraphBuilder, as_dict, graph_from_run, verb_for
from .model import (
    EDGE_RULES,
    NAVIGATION_EDGES,
    Edge,
    EdgeType,
    GraphError,
    InvalidEdge,
    Node,
    NodeType,
    UnknownNode,
    make_id,
    normalize_url,
    slug,
    validate_edge,
)
from .prioritize import Candidate, explain, next_target, rank_candidates
from .snapshot import (
    SNAPSHOT_SCHEMA_VERSION,
    GraphDiff,
    SnapshotStore,
    content_hash,
    diff_snapshots,
    empty_snapshot,
    restore,
    snapshot,
)

__all__ = [
    "EDGE_RULES",
    "NAVIGATION_EDGES",
    "SNAPSHOT_SCHEMA_VERSION",
    "BehaviorGraph",
    "Candidate",
    "CoverageReport",
    "CoverageTracker",
    "Edge",
    "EdgeType",
    "GraphBuilder",
    "GraphDiff",
    "GraphError",
    "InvalidEdge",
    "Loop",
    "Node",
    "NodeType",
    "SnapshotStore",
    "UnknownNode",
    "UntestedPath",
    "as_dict",
    "bfs",
    "build_report",
    "content_hash",
    "explain",
    "diff_snapshots",
    "empty_snapshot",
    "find_cycles",
    "graph_from_run",
    "make_id",
    "merge_graphs",
    "next_target",
    "normalize_url",
    "rank_candidates",
    "reachable",
    "reachable_from_any",
    "restore",
    "shortest_path",
    "slug",
    "snapshot",
    "tarjan_scc",
    "validate_edge",
    "verb_for",
]
