"""Versionable graph snapshots: save, load, compare.

A snapshot is plain JSON with a schema version and a content hash, so snapshots
from different runs (or different versions of UGENTIX) can be diffed and stored
next to a report without a database.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .graph import BehaviorGraph

SNAPSHOT_SCHEMA_VERSION = 1


VOLATILE_NODE_FIELDS = ("visits", "first_seen", "last_seen")
VOLATILE_EDGE_FIELDS = ("count",)


def _canonical(graph: BehaviorGraph) -> str:
    """Structure only: visit counts and timestamps do not change the version."""
    nodes = [{k: v for k, v in node.items() if k not in VOLATILE_NODE_FIELDS}
             for node in graph.to_dict()["nodes"]]
    edges = [{k: v for k, v in edge.items() if k not in VOLATILE_EDGE_FIELDS}
             for edge in graph.to_dict()["edges"]]
    payload = {"name": graph.name, "nodes": nodes, "edges": edges}
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def content_hash(graph: BehaviorGraph) -> str:
    """Stable hash of node/edge content: same graph in, same version id out."""
    return hashlib.sha256(_canonical(graph).encode("utf-8")).hexdigest()[:16]


def snapshot(graph: BehaviorGraph, label: str = "", coverage: dict | None = None,
             run_id: str | None = None, extra: dict | None = None) -> dict[str, Any]:
    """Build a serialisable, versioned snapshot of the graph."""
    digest = content_hash(graph)
    return {
        "schema": SNAPSHOT_SCHEMA_VERSION,
        "version": digest,
        "label": label,
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stats": graph.stats(),
        "coverage": coverage or {},
        "graph": graph.to_dict(),
        "extra": dict(extra or {}),
    }


def restore(snap: dict[str, Any]) -> BehaviorGraph:
    """Rebuild the graph from a snapshot dict."""
    schema = snap.get("schema")
    if schema != SNAPSHOT_SCHEMA_VERSION:
        raise ValueError(f"unsupported snapshot schema {schema!r}, expected {SNAPSHOT_SCHEMA_VERSION}")
    return BehaviorGraph.from_dict(snap["graph"])


@dataclass
class GraphDiff:
    """What changed between two snapshots."""

    from_version: str
    to_version: str
    nodes_added: list[str] = field(default_factory=list)
    nodes_removed: list[str] = field(default_factory=list)
    edges_added: list[str] = field(default_factory=list)
    edges_removed: list[str] = field(default_factory=list)
    edge_counts_changed: dict[str, tuple[int, int]] = field(default_factory=dict)
    coverage_delta: dict[str, float] = field(default_factory=dict)

    @property
    def identical(self) -> bool:
        return not (self.nodes_added or self.nodes_removed or self.edges_added
                    or self.edges_removed or self.edge_counts_changed)

    def summary(self) -> str:
        if self.identical:
            return "no structural change"
        parts = []
        if self.nodes_added:
            parts.append(f"{len(self.nodes_added)} new node(s)")
        if self.nodes_removed:
            parts.append(f"{len(self.nodes_removed)} node(s) gone")
        if self.edges_added:
            parts.append(f"{len(self.edges_added)} new edge(s)")
        if self.edges_removed:
            parts.append(f"{len(self.edges_removed)} edge(s) gone")
        if self.edge_counts_changed:
            parts.append(f"{len(self.edge_counts_changed)} edge(s) seen more often")
        return ", ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "from_version": self.from_version,
            "to_version": self.to_version,
            "identical": self.identical,
            "summary": self.summary(),
            "nodes_added": self.nodes_added,
            "nodes_removed": self.nodes_removed,
            "edges_added": self.edges_added,
            "edges_removed": self.edges_removed,
            "edge_counts_changed": {k: list(v) for k, v in self.edge_counts_changed.items()},
            "coverage_delta": self.coverage_delta,
        }


def _edge_label(edge: dict[str, Any]) -> str:
    return f"{edge['source']} -[{edge['type']}]-> {edge['target']}"


def diff_snapshots(before: dict[str, Any], after: dict[str, Any]) -> GraphDiff:
    """Compare two snapshots taken with `snapshot()`."""
    old_graph = BehaviorGraph.from_dict(before["graph"])
    new_graph = BehaviorGraph.from_dict(after["graph"])
    old_nodes, new_nodes = set(old_graph.node_ids()), set(new_graph.node_ids())
    old_edges = {e.key: e for e in old_graph.edges()}
    new_edges = {e.key: e for e in new_graph.edges()}
    changed = {}
    for key, edge in new_edges.items():
        if key in old_edges and old_edges[key].count != edge.count:
            changed[_edge_label(edge.to_dict())] = (old_edges[key].count, edge.count)
    old_cov = before.get("coverage") or {}
    new_cov = after.get("coverage") or {}
    delta = {}
    for key, value in new_cov.items():
        if isinstance(value, (int, float)) and isinstance(old_cov.get(key), (int, float)):
            delta[key] = round(float(value) - float(old_cov[key]), 4)
    return GraphDiff(
        from_version=str(before.get("version", "")),
        to_version=str(after.get("version", "")),
        nodes_added=sorted(new_nodes - old_nodes),
        nodes_removed=sorted(old_nodes - new_nodes),
        edges_added=sorted(_edge_label(e.to_dict()) for k, e in new_edges.items() if k not in old_edges),
        edges_removed=sorted(_edge_label(e.to_dict()) for k, e in old_edges.items() if k not in new_edges),
        edge_counts_changed=changed,
        coverage_delta=delta,
    )


class SnapshotStore:
    """A directory of snapshots, one JSON file each, ordered by creation time."""

    def __init__(self, directory: str) -> None:
        self.directory = directory
        os.makedirs(directory, exist_ok=True)

    def _path(self, version: str, created_at: str, index: int) -> str:
        stamp = created_at.replace(":", "").replace("-", "")[:15]
        return os.path.join(self.directory, f"{stamp}-{index:04d}-{version}.json")

    def save(self, graph: BehaviorGraph, label: str = "", coverage: dict | None = None,
             run_id: str | None = None, extra: dict | None = None) -> dict[str, Any]:
        snap = snapshot(graph, label=label, coverage=coverage, run_id=run_id, extra=extra)
        path = self._path(snap["version"], snap["created_at"], len(self.paths()))
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(snap, handle, ensure_ascii=False, indent=2)
        snap["path"] = path
        return snap

    def paths(self) -> list[str]:
        return sorted(f for f in os.listdir(self.directory) if f.endswith(".json"))

    def load(self, path: str) -> dict[str, Any]:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)

    def latest(self) -> dict[str, Any] | None:
        paths = self.paths()
        return self.load(os.path.join(self.directory, paths[-1])) if paths else None

    def history(self) -> list[dict[str, Any]]:
        out = []
        for name in self.paths():
            snap = self.load(os.path.join(self.directory, name))
            out.append({
                "version": snap.get("version"),
                "label": snap.get("label", ""),
                "created_at": snap.get("created_at"),
                "nodes": (snap.get("stats") or {}).get("nodes"),
                "edges": (snap.get("stats") or {}).get("edges"),
                "path": os.path.join(self.directory, name),
            })
        return out

    def diff_last_two(self) -> GraphDiff | None:
        paths = self.paths()
        if len(paths) < 2:
            return None
        return diff_snapshots(self.load(os.path.join(self.directory, paths[-2])),
                              self.load(os.path.join(self.directory, paths[-1])))


def empty_snapshot() -> dict[str, Any]:
    """A valid snapshot of an empty graph, useful as a baseline in tests."""
    return snapshot(BehaviorGraph(name="empty"), label="baseline")
