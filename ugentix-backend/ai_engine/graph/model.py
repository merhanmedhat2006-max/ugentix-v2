"""Node and edge vocabulary for the UGENTIX product behaviour graph.

Pure data and validation, no third-party imports, so the package runs on the
repo's existing requirements without editing requirements.txt.

The graph records what a product is made of and what happened to it during a
simulation run: pages, components, features, actions, states, workflows, API
endpoints, errors, test cases and personas, joined by eight typed edges.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


class GraphError(ValueError):
    """Base class for behaviour-graph errors."""


class InvalidEdge(GraphError):
    """The edge type does not allow this (source type, target type) pair."""


class UnknownNode(GraphError):
    """An edge referenced a node that is not in the graph."""


class NodeType(str, Enum):
    PAGE = "page"
    COMPONENT = "component"
    FEATURE = "feature"
    ACTION = "action"
    STATE = "state"
    WORKFLOW = "workflow"
    API_ENDPOINT = "api_endpoint"
    ERROR = "error"
    TEST_CASE = "test_case"
    PERSONA = "persona"


class EdgeType(str, Enum):
    NAVIGATES_TO = "navigates_to"
    TRIGGERS = "triggers"
    DEPENDS_ON = "depends_on"
    FAILS_AT = "fails_at"
    BLOCKS = "blocks"
    AFFECTS = "affects"
    REQUIRES = "requires"
    TESTED_BY = "tested_by"


N = NodeType
E = EdgeType

#: Which (source type, target type) pairs each edge type may connect. An edge
#: outside this table is a modelling bug, so it raises instead of quietly
#: producing a graph that coverage and prioritisation cannot interpret.
EDGE_RULES: dict[EdgeType, frozenset[tuple[NodeType, NodeType]]] = {
    E.NAVIGATES_TO: frozenset({
        (N.PAGE, N.PAGE), (N.ACTION, N.PAGE), (N.STATE, N.PAGE),
    }),
    E.TRIGGERS: frozenset({
        (N.ACTION, N.STATE), (N.ACTION, N.API_ENDPOINT), (N.ACTION, N.ERROR),
        (N.ACTION, N.WORKFLOW), (N.STATE, N.ACTION), (N.PAGE, N.ERROR),
        (N.PAGE, N.WORKFLOW), (N.PAGE, N.STATE), (N.COMPONENT, N.ERROR),
    }),
    E.DEPENDS_ON: frozenset({
        (N.FEATURE, N.PAGE), (N.FEATURE, N.COMPONENT), (N.FEATURE, N.API_ENDPOINT),
        (N.FEATURE, N.FEATURE), (N.WORKFLOW, N.FEATURE), (N.WORKFLOW, N.WORKFLOW),
        (N.COMPONENT, N.API_ENDPOINT), (N.STATE, N.API_ENDPOINT), (N.STATE, N.STATE),
        (N.TEST_CASE, N.FEATURE), (N.TEST_CASE, N.WORKFLOW), (N.PAGE, N.COMPONENT),
    }),
    E.FAILS_AT: frozenset({
        (N.ACTION, N.PAGE), (N.ACTION, N.ERROR), (N.PAGE, N.ERROR),
        (N.COMPONENT, N.ERROR), (N.WORKFLOW, N.ERROR),
    }),
    E.BLOCKS: frozenset({
        (N.ERROR, N.ACTION), (N.ERROR, N.PAGE), (N.ERROR, N.STATE),
        (N.ERROR, N.WORKFLOW), (N.ERROR, N.ERROR),
    }),
    E.AFFECTS: frozenset({
        (N.ERROR, N.FEATURE), (N.ERROR, N.WORKFLOW), (N.ERROR, N.PERSONA),
        (N.PAGE, N.PERSONA), (N.COMPONENT, N.PERSONA), (N.ACTION, N.PERSONA),
        (N.FEATURE, N.PERSONA), (N.STATE, N.PERSONA),
    }),
    E.REQUIRES: frozenset({
        (N.ACTION, N.COMPONENT), (N.ACTION, N.STATE), (N.ACTION, N.API_ENDPOINT),
        (N.WORKFLOW, N.PAGE), (N.WORKFLOW, N.ACTION), (N.WORKFLOW, N.COMPONENT),
        (N.FEATURE, N.STATE), (N.TEST_CASE, N.PAGE), (N.TEST_CASE, N.COMPONENT),
    }),
    E.TESTED_BY: frozenset({
        (N.PAGE, N.TEST_CASE), (N.ACTION, N.TEST_CASE), (N.FEATURE, N.TEST_CASE),
        (N.WORKFLOW, N.TEST_CASE), (N.COMPONENT, N.TEST_CASE),
        (N.STATE, N.TEST_CASE), (N.API_ENDPOINT, N.TEST_CASE), (N.ERROR, N.TEST_CASE),
    }),
}

#: Edge types that mean "the user moved on to something else". Coverage and
#: loop detection treat these as the navigation surface.
NAVIGATION_EDGES: frozenset[EdgeType] = frozenset({E.NAVIGATES_TO, E.TRIGGERS, E.REQUIRES})

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_DEFAULT_PORTS = {"http": "80", "https": "443"}


def slug(text: str, max_len: int = 64) -> str:
    """Lowercase, hyphen-separated, stable key fragment."""
    out = _SLUG_RE.sub("-", str(text).strip().lower()).strip("-")
    return (out[:max_len].strip("-")) or "unknown"


def normalize_url(url: str) -> str:
    """Canonical page key: the same page in gives the same key out.

    Drops the fragment, default ports, a trailing slash and query-parameter
    order; keeps path and query because they usually change the content.
    """
    raw = str(url or "").strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    if not parts.scheme and not parts.netloc:
        parts = urlsplit("https://" + raw.lstrip("/"))
    scheme = (parts.scheme or "https").lower()
    host = (parts.hostname or "").lower()
    port = parts.port
    netloc = host
    if port and str(port) != _DEFAULT_PORTS.get(scheme):
        netloc = f"{host}:{port}"
    path = parts.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return urlunsplit((scheme, netloc, path, query, ""))


def make_id(node_type: NodeType, *parts: Any) -> str:
    """Build a stable node id, e.g. ``page:https-example-com-login``."""
    cleaned = [slug(p) for p in parts if str(p or "").strip()]
    if not cleaned:
        raise GraphError(f"node id for {NodeType(node_type).value} needs at least one key part")
    return f"{NodeType(node_type).value}:" + ":".join(cleaned)


def _jsonable(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_jsonable(v) for v in value]
    return str(value)


@dataclass
class Node:
    """One thing in the product, as the graph knows it."""

    id: str
    type: NodeType
    label: str = ""
    attributes: dict[str, Any] = field(default_factory=dict)
    visits: int = 1
    first_seen: int = 0
    last_seen: int = 0

    def __post_init__(self) -> None:
        self.type = NodeType(self.type)
        if not str(self.id).strip():
            raise GraphError("node id must not be empty")
        self.attributes = dict(self.attributes or {})
        self.label = self.label or str(self.attributes.get("label") or self.id.split(":", 1)[-1])

    def touch(self, seq: int, **attributes: Any) -> "Node":
        """Count another sighting of the same node and merge new attributes."""
        self.visits += 1
        self.last_seen = seq
        if self.first_seen == 0:
            self.first_seen = seq
        for key, value in attributes.items():
            if value is not None:
                self.attributes[key] = value
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type.value,
            "label": self.label,
            "visits": int(self.visits),
            "first_seen": int(self.first_seen),
            "last_seen": int(self.last_seen),
            "attributes": _jsonable(self.attributes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Node":
        return cls(
            id=str(data["id"]),
            type=NodeType(data["type"]),
            label=str(data.get("label") or ""),
            attributes=dict(data.get("attributes") or {}),
            visits=int(data.get("visits", 1)),
            first_seen=int(data.get("first_seen", 0)),
            last_seen=int(data.get("last_seen", 0)),
        )


@dataclass
class Edge:
    """A typed, weighted relationship between two nodes."""

    source: str
    target: str
    type: EdgeType
    weight: float = 1.0
    count: int = 1
    attributes: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.type = EdgeType(self.type)
        self.weight = float(self.weight)
        self.attributes = dict(self.attributes or {})

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.source, self.target, self.type.value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "target": self.target,
            "type": self.type.value,
            "weight": round(float(self.weight), 6),
            "count": int(self.count),
            "attributes": _jsonable(self.attributes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Edge":
        return cls(
            source=str(data["source"]),
            target=str(data["target"]),
            type=EdgeType(data["type"]),
            weight=float(data.get("weight", 1.0)),
            count=int(data.get("count", 1)),
            attributes=dict(data.get("attributes") or {}),
        )


def validate_edge(edge: Edge, nodes: dict[str, Node]) -> None:
    """Raise if an edge is unknown, points at a missing node, or breaks EDGE_RULES."""
    for end in (edge.source, edge.target):
        if end not in nodes:
            raise UnknownNode(f"edge {edge.key} references unknown node {end!r}")
    src_type, dst_type = nodes[edge.source].type, nodes[edge.target].type
    allowed = EDGE_RULES[edge.type]
    if (src_type, dst_type) not in allowed:
        raise InvalidEdge(
            f"{edge.type.value} cannot connect {src_type.value} -> {dst_type.value} "
            f"(allowed: {', '.join(sorted(f'{a.value}->{b.value}' for a, b in allowed))})"
        )
