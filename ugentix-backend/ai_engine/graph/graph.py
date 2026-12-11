"""In-repo graph container with an optional networkx bridge.

The container itself is a dict-of-dicts so the package needs no new
dependency. When networkx happens to be installed the graph can be exported to
it (`to_networkx`) and rebuilt from it (`from_networkx`); all analysis in this
package also runs without networkx.
"""
from __future__ import annotations

import json
from collections import defaultdict
from typing import Any, Iterable, Iterator

from .model import (
    Edge,
    EdgeType,
    NAVIGATION_EDGES,
    Node,
    NodeType,
    UnknownNode,
    make_id,
    normalize_url,
    validate_edge,
)


class BehaviorGraph:
    """A directed, typed, weighted multigraph of product behaviour.

    Every edge is unique per (source, target, type); repeating the same edge
    raises its `count` instead of creating a duplicate.
    """

    def __init__(self, name: str = "product", meta: dict[str, Any] | None = None) -> None:
        self.name = name
        self.meta: dict[str, Any] = dict(meta or {})
        self._nodes: dict[str, Node] = {}
        self._edges: dict[tuple[str, str, str], Edge] = {}
        self._out: dict[str, set[str]] = defaultdict(set)
        self._in: dict[str, set[str]] = defaultdict(set)
        self._seq = 0

    # ---------------------------------------------------------------- basics
    def __len__(self) -> int:
        return len(self._nodes)

    def __contains__(self, node_id: object) -> bool:
        return node_id in self._nodes

    def __iter__(self) -> Iterator[Node]:
        return iter(self.nodes())

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    @property
    def seq(self) -> int:
        return self._seq

    # ----------------------------------------------------------------- nodes
    def add_node(self, node_type: NodeType, *parts: Any, node_id: str | None = None,
                 label: str = "", **attributes: Any) -> Node:
        """Create the node, or count another sighting if it already exists."""
        if node_type is NodeType.PAGE and parts and not node_id:
            parts = (normalize_url(str(parts[0])),)
        nid = node_id or make_id(node_type, *parts)
        seq = self._next_seq()
        existing = self._nodes.get(nid)
        if existing is not None:
            existing.touch(seq, **attributes)
            if label:
                existing.label = label
            return existing
        node = Node(id=nid, type=node_type, label=label, attributes=dict(attributes),
                    visits=1, first_seen=seq, last_seen=seq)
        self._nodes[nid] = node
        return node

    def add_page(self, url: str, **attributes: Any) -> Node:
        title = str(attributes.pop("title", "") or "")
        if title:
            attributes["title"] = title
        return self.add_node(NodeType.PAGE, url, label=title, **attributes)

    def get(self, node_id: str) -> Node | None:
        return self._nodes.get(node_id)

    def require(self, node_id: str) -> Node:
        node = self._nodes.get(node_id)
        if node is None:
            raise UnknownNode(f"no node {node_id!r} in graph {self.name!r}")
        return node

    def nodes(self, node_type: NodeType | None = None) -> list[Node]:
        items = list(self._nodes.values())
        if node_type is not None:
            wanted = NodeType(node_type)
            items = [n for n in items if n.type is wanted]
        return sorted(items, key=lambda n: n.id)

    def node_ids(self, node_type: NodeType | None = None) -> list[str]:
        return [n.id for n in self.nodes(node_type)]

    def remove_node(self, node_id: str) -> None:
        self._nodes.pop(node_id, None)
        for key in [k for k in self._edges if node_id in (k[0], k[1])]:
            del self._edges[key]
        self._out.pop(node_id, None)
        self._in.pop(node_id, None)
        for src in list(self._out):
            self._out[src].discard(node_id)
        for dst in list(self._in):
            self._in[dst].discard(node_id)

    # ----------------------------------------------------------------- edges
    def add_edge(self, source: str, target: str, edge_type: EdgeType, weight: float = 1.0,
                 **attributes: Any) -> Edge:
        """Add or reinforce an edge. Validates node types against EDGE_RULES."""
        etype = EdgeType(edge_type)
        edge = Edge(source=source, target=target, type=etype, weight=weight, count=1,
                    attributes=dict(attributes))
        validate_edge(edge, self._nodes)
        key = edge.key
        existing = self._edges.get(key)
        if existing is not None:
            existing.count += 1
            existing.weight = max(existing.weight, float(weight))
            existing.attributes.update({k: v for k, v in attributes.items() if v is not None})
            return existing
        self._edges[key] = edge
        self._out[source].add(target)
        self._in[target].add(source)
        return edge

    def edges(self, edge_type: EdgeType | None = None) -> list[Edge]:
        items = list(self._edges.values())
        if edge_type is not None:
            wanted = EdgeType(edge_type)
            items = [e for e in items if e.type is wanted]
        return sorted(items, key=lambda e: (e.source, e.target, e.type.value))

    def edge(self, source: str, target: str, edge_type: EdgeType) -> Edge | None:
        return self._edges.get((source, target, EdgeType(edge_type).value))

    def out_edges(self, node_id: str, edge_types: Iterable[EdgeType] | None = None) -> list[Edge]:
        return self._incident(node_id, edge_types, outgoing=True)

    def in_edges(self, node_id: str, edge_types: Iterable[EdgeType] | None = None) -> list[Edge]:
        return self._incident(node_id, edge_types, outgoing=False)

    def _incident(self, node_id: str, edge_types: Iterable[EdgeType] | None, outgoing: bool) -> list[Edge]:
        wanted = {EdgeType(t) for t in edge_types} if edge_types else None
        keys = [k for k in self._edges if (k[0] if outgoing else k[1]) == node_id]
        out = []
        for k in keys:
            e = self._edges[k]
            if wanted is None or e.type in wanted:
                out.append(e)
        return sorted(out, key=lambda e: (e.source, e.target, e.type.value))

    def successors(self, node_id: str, edge_types: Iterable[EdgeType] | None = None) -> list[str]:
        return sorted({e.target for e in self.out_edges(node_id, edge_types)})

    def predecessors(self, node_id: str, edge_types: Iterable[EdgeType] | None = None) -> list[str]:
        return sorted({e.source for e in self.in_edges(node_id, edge_types)})

    def in_degree(self, node_id: str) -> int:
        return len(self.predecessors(node_id))

    def out_degree(self, node_id: str) -> int:
        return len(self.successors(node_id))

    # ------------------------------------------------------------ navigation
    def navigation_adjacency(self, target_types: Iterable[NodeType] | None = None) -> dict[str, list[str]]:
        """Adjacency over navigation-ish edges into places a user can stand.

        Only edges in NAVIGATION_EDGES count, and only when the target is a
        page, state, workflow or feature: an error node is an outcome, not a
        place, so it is not a hop.
        """
        allowed = set(target_types or (NodeType.PAGE, NodeType.STATE,
                                       NodeType.WORKFLOW, NodeType.FEATURE))
        adj: dict[str, set[str]] = {nid: set() for nid in self._nodes}
        for e in self._edges.values():
            if e.type in NAVIGATION_EDGES and self._nodes[e.target].type in allowed:
                adj.setdefault(e.source, set()).add(e.target)
        return {k: sorted(v) for k, v in adj.items()}

    def entry_pages(self) -> list[str]:
        """Pages with no navigation edge into them: where a run can start."""
        pages = [n.id for n in self.nodes(NodeType.PAGE)]
        return [p for p in pages if not any(
            e.type in NAVIGATION_EDGES and e.target == p for e in self._edges.values())]

    def subgraph(self, node_ids: Iterable[str]) -> "BehaviorGraph":
        keep = set(node_ids)
        sub = BehaviorGraph(name=f"{self.name}:subgraph", meta=dict(self.meta))
        for nid in sorted(keep):
            if nid in self._nodes:
                node = self._nodes[nid]
                sub._nodes[nid] = Node.from_dict(node.to_dict())
        for e in self.edges():
            if e.source in keep and e.target in keep:
                sub._edges[e.key] = Edge.from_dict(e.to_dict())
                sub._out[e.source].add(e.target)
                sub._in[e.target].add(e.source)
        sub._seq = self._seq
        return sub

    # ------------------------------------------------------------ reporting
    def stats(self) -> dict[str, Any]:
        by_type = {t.value: 0 for t in NodeType}
        for n in self._nodes.values():
            by_type[n.type.value] += 1
        by_edge = {t.value: 0 for t in EdgeType}
        for e in self._edges.values():
            by_edge[e.type.value] += 1
        return {
            "name": self.name,
            "nodes": len(self._nodes),
            "edges": len(self._edges),
            "nodes_by_type": by_type,
            "edges_by_type": by_edge,
            "events": self._seq,
        }

    # ------------------------------------------------------------ (de)serialise
    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "meta": dict(self.meta),
            "events": self._seq,
            "nodes": [n.to_dict() for n in self.nodes()],
            "edges": [e.to_dict() for e in self.edges()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BehaviorGraph":
        graph = cls(name=str(data.get("name") or "product"), meta=dict(data.get("meta") or {}))
        for nd in data.get("nodes") or []:
            node = Node.from_dict(nd)
            graph._nodes[node.id] = node
        for ed in data.get("edges") or []:
            edge = Edge.from_dict(ed)
            graph._edges[edge.key] = edge
            graph._out[edge.source].add(edge.target)
            graph._in[edge.target].add(edge.source)
        graph._seq = int(data.get("events") or max(
            [n.last_seen for n in graph._nodes.values()] + [0]))
        return graph

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False, sort_keys=False)

    @classmethod
    def from_json(cls, text: str) -> "BehaviorGraph":
        return cls.from_dict(json.loads(text))

    # ------------------------------------------------------------ networkx
    def to_networkx(self) -> Any:
        """Export as a networkx MultiDiGraph. Raises ImportError if absent."""
        import networkx as nx  # noqa: PLC0415 - optional dependency, imported on demand

        g = nx.MultiDiGraph(name=self.name)
        for n in self.nodes():
            g.add_node(n.id, type=n.type.value, label=n.label, visits=n.visits,
                       first_seen=n.first_seen, last_seen=n.last_seen, **n.attributes)
        for e in self.edges():
            g.add_edge(e.source, e.target, key=e.type.value, type=e.type.value,
                       weight=e.weight, count=e.count, **e.attributes)
        return g

    @classmethod
    def from_networkx(cls, g: Any, name: str = "product") -> "BehaviorGraph":
        graph = cls(name=name)
        for nid, data in g.nodes(data=True):
            node_type = data.get("type", NodeType.PAGE.value)
            graph._nodes[nid] = Node(
                id=nid, type=NodeType(node_type), label=str(data.get("label") or ""),
                attributes={k: v for k, v in data.items() if k not in ("type", "label")},
                visits=int(data.get("visits", 1)),
                first_seen=int(data.get("first_seen", 0)),
                last_seen=int(data.get("last_seen", 0)),
            )
        for u, v, data in g.edges(data=True):
            etype = data.get("type")
            if etype is None:
                continue
            edge = Edge(source=u, target=v, type=EdgeType(etype),
                        weight=float(data.get("weight", 1.0)), count=int(data.get("count", 1)),
                        attributes={k: val for k, val in data.items()
                                    if k not in ("type", "weight", "count")})
            graph._edges[edge.key] = edge
            graph._out[u].add(v)
            graph._in[v].add(u)
        return graph


def merge_graphs(graphs: Iterable[BehaviorGraph], name: str = "merged") -> BehaviorGraph:
    """Combine per-agent or per-run graphs into one, summing visit counts."""
    merged = BehaviorGraph(name=name)
    for g in graphs:
        merged.meta.update({k: v for k, v in g.meta.items() if k not in merged.meta})
        for n in g.nodes():
            data = n.to_dict()
            target = merged._nodes.get(n.id)
            if target is None:
                merged._nodes[n.id] = Node.from_dict(data)
            else:
                target.visits += n.visits
                target.first_seen = min([x for x in (target.first_seen, n.first_seen) if x] or [0])
                target.last_seen = max(target.last_seen, n.last_seen)
                target.attributes.update(n.attributes)
        for e in g.edges():
            existing = merged._edges.get(e.key)
            if existing is None:
                merged._edges[e.key] = Edge.from_dict(e.to_dict())
                merged._out[e.source].add(e.target)
                merged._in[e.target].add(e.source)
            else:
                existing.count += e.count
                existing.weight = max(existing.weight, e.weight)
                existing.attributes.update(e.attributes)
    merged._seq = max([g.seq for g in graphs] + [0])
    return merged
