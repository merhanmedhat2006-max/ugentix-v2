"""Turn engine records into a behaviour graph.

`GraphBuilder` accepts the plain dicts/dataclasses the AI engine already
produces (a Step is anything with agent_id, action_type, description, page_url,
ok, error_code, message, meta) and records them as typed nodes and edges. It
also drives a `CoverageTracker` at the same time, so one pass over a run gives
both the graph and its coverage.

Nothing here imports the engine, so it can be tested with plain dicts and stays
independent of Playwright.
"""
from __future__ import annotations

from dataclasses import is_dataclass
from typing import Any, Iterable

from .coverage import CoverageTracker
from .graph import BehaviorGraph
from .model import EdgeType, Node, NodeType, normalize_url, slug

E = EdgeType

#: Engine action_type -> the verb used in action node ids.
VERBS = {
    "click": "click",
    "type": "type",
    "input": "type",
    "form_submit": "submit",
    "submit": "submit",
    "scroll": "scroll",
    "back": "back",
    "goto": "goto",
    "navigation": "goto",
    "finish": "finish",
    "agent_finish": "finish",
    "keyboard_navigation": "keyboard",
    "label_check": "check-label",
    "goal_check": "check-goal",
    "agent_note": "note",
    "safety_block": "blocked",
    "agent_error": "crash",
}


def as_dict(record: Any) -> dict[str, Any]:
    """Read a dataclass, a plain object or a dict into a dict."""
    if isinstance(record, dict):
        return dict(record)
    if is_dataclass(record) or hasattr(record, "__dict__"):
        return {k: v for k, v in vars(record).items()}
    raise TypeError(f"cannot read {type(record).__name__} as a record")


def verb_for(action_type: str) -> str:
    return VERBS.get(str(action_type or "").strip().lower(), slug(action_type or "action", 24))


class GraphBuilder:
    """Builds one graph and its coverage tracker from a stream of records."""

    def __init__(self, name: str = "product", meta: dict[str, Any] | None = None) -> None:
        self.graph = BehaviorGraph(name=name, meta=meta)
        self.tracker = CoverageTracker()
        self._last_page: dict[str, str] = {}
        self.events = 0

    # ------------------------------------------------------------- nodes
    def page(self, url: str, title: str = "") -> Node:
        clean = normalize_url(url)
        node = self.graph.add_page(clean, title=title)
        if title:
            node.label = title
        self.tracker.visit(node.id)
        return node

    def action(self, agent_id: str, action_type: str, description: str, page_url: str) -> Node:
        verb = verb_for(action_type)
        label = description or verb
        node = self.graph.add_node(NodeType.ACTION, verb, label, label=label, agent=agent_id,
                                   verb=verb)
        self.tracker.visit(node.id)
        return node

    def component(self, page_url: str, label: str) -> Node:
        page = self.page(page_url)
        comp = self.graph.add_node(NodeType.COMPONENT, page.id, label, label=label)
        self.graph.add_edge(page.id, comp.id, E.DEPENDS_ON)
        self.tracker.visit(comp.id)
        return comp

    def error(self, code: str, page_url: str = "", message: str = "", severity: str = "medium") -> Node:
        parts = [code] + ([normalize_url(page_url)] if page_url else [])
        node = self.graph.add_node(NodeType.ERROR, *parts, label=code, code=code,
                                   message=message, severity=severity)
        return node

    def state(self, page_url: str, name: str) -> Node:
        node = self.graph.add_node(NodeType.STATE, normalize_url(page_url), name, label=name)
        return node

    def feature(self, name: str) -> Node:
        return self.graph.add_node(NodeType.FEATURE, name, label=name)

    def workflow(self, name: str) -> Node:
        return self.graph.add_node(NodeType.WORKFLOW, name, label=name)

    def api_endpoint(self, path: str, method: str = "GET") -> Node:
        return self.graph.add_node(NodeType.API_ENDPOINT, method, path, label=f"{method.upper()} {path}",
                                   method=method.upper(), path=path)

    def test_case(self, name: str) -> Node:
        return self.graph.add_node(NodeType.TEST_CASE, name, label=name)

    def persona(self, name: str, weights: dict[str, float] | None = None) -> Node:
        return self.graph.add_node(NodeType.PERSONA, name, label=name,
                                   weights=dict(weights or {}))

    # ------------------------------------------------------------- records
    def step(self, record: Any) -> dict[str, Any]:
        """Record one engine Step (dict or dataclass). Returns what was added."""
        data = as_dict(record)
        agent = str(data.get("agent_id") or "agent")
        page_url = str(data.get("page_url") or data.get("url") or "")
        ok = bool(data.get("ok", True))
        error_code = data.get("error_code")
        message = data.get("message") or ""
        meta = dict(data.get("meta") or {})
        description = str(data.get("description") or "")
        action_type = str(data.get("action_type") or "action")

        self.events += 1
        page = self.page(page_url, title=str(meta.get("title") or ""))
        action = self.action(agent, action_type, description, page_url)
        added: dict[str, Any] = {"page": page.id, "action": action.id, "edges": []}

        previous = self._last_page.get(agent)
        if previous and previous != page.id:
            self.graph.add_edge(previous, page.id, E.NAVIGATES_TO, weight=float(meta.get("load_ms") or 1.0))
            self.tracker.traverse(previous, page.id)
            added["edges"].append(("navigates_to", previous, page.id))
        self._last_page[agent] = page.id
        self.tracker.trace_step(agent, page.id)

        verb = verb_for(action_type)
        if verb in ("click", "type", "submit", "keyboard"):
            comp = self.component(page_url, description or verb)
            self.graph.add_edge(action.id, comp.id, E.REQUIRES)
            added["edges"].append(("requires", action.id, comp.id))

        if not ok:
            self.tracker.record_failure(page.id)
            self.graph.add_edge(action.id, page.id, E.FAILS_AT)
            added["edges"].append(("fails_at", action.id, page.id))
            if error_code:
                err = self.error(str(error_code), page_url, message)
                self.graph.add_edge(action.id, err.id, E.FAILS_AT)
                self.graph.add_edge(err.id, action.id, E.BLOCKS)
                added["edges"].append(("fails_at", action.id, err.id))
                added["error"] = err.id
            if meta.get("kind") == "goal":
                goal = str(meta.get("goal") or description)
                wf = self.workflow(goal)
                tc = self.test_case(goal)
                self.graph.add_edge(tc.id, wf.id, E.DEPENDS_ON)
                self.graph.add_edge(wf.id, tc.id, E.TESTED_BY)
                err = self.error("goal-not-completed", page_url, message)
                self.graph.add_edge(err.id, wf.id, E.BLOCKS)
                added["workflow"] = wf.id
                added["edges"].append(("blocks", err.id, wf.id))
        else:
            if meta.get("navigated") or meta.get("changed"):
                state = self.state(page_url, f"after-{verb}")
                self.graph.add_edge(action.id, state.id, E.TRIGGERS)
                added["edges"].append(("triggers", action.id, state.id))
            if verb == "finish" and meta.get("goal"):
                wf = self.workflow(str(meta["goal"]))
                tc = self.test_case(str(meta["goal"]))
                self.graph.add_edge(wf.id, tc.id, E.TESTED_BY)
                self.graph.add_edge(page.id, tc.id, E.TESTED_BY)
                self.tracker.test(page.id)
                self.tracker.test(tc.id)
                added["workflow"] = wf.id
        return added

    def finding(self, record: Any) -> Node:
        """Record one detector finding as an error node tied to its page."""
        data = as_dict(record)
        issue_type = str(data.get("issue_type") or "issue")
        page_url = str(data.get("page_url") or "")
        err = self.error(issue_type, page_url, str(data.get("description") or ""),
                         severity=str(data.get("severity") or "medium"))
        err.attributes["agent_id"] = data.get("agent_id")
        if page_url:
            page = self.page(page_url)
            self.graph.add_edge(page.id, err.id, E.TRIGGERS)
            self.tracker.record_failure(page.id)
        return err

    def friction(self, page_url: str, persona: str, reason: str = "", weight: float = 1.0) -> None:
        """Record that a persona hit friction on a page (drives AFFECTS edges)."""
        page = self.page(page_url)
        person = self.persona(persona)
        self.graph.add_edge(page.id, person.id, E.AFFECTS, weight=weight, reason=reason)

    def observation(self, record: Any) -> Node:
        """Record an observed page: page node plus its links as navigation edges."""
        data = as_dict(record)
        page = self.page(str(data.get("url") or ""), title=str(data.get("title") or ""))
        base = str(data.get("url") or "")
        for link in data.get("links") or []:
            href = link.get("href") if isinstance(link, dict) else None
            if not href:
                continue
            target_url = href if "://" in str(href) else f"{base.rstrip('/')}/{str(href).lstrip('/')}"
            target = self.page(target_url)
            self.graph.add_edge(page.id, target.id, E.NAVIGATES_TO, discovered=True)
        for form in data.get("forms") or []:
            label = f"form-{form.get('index', 0)}" if isinstance(form, dict) else "form"
            comp = self.graph.add_node(NodeType.COMPONENT, page.id, label, label=label)
            self.graph.add_edge(page.id, comp.id, E.DEPENDS_ON)
        return page

    # ------------------------------------------------------------- bulk
    def build(self, steps: Iterable[Any] = (), findings: Iterable[Any] = (),
              observations: Iterable[Any] = (), goals: Iterable[str] = ()) -> "GraphBuilder":
        for goal in goals:
            wf = self.workflow(goal)
            tc = self.test_case(goal)
            self.graph.add_edge(wf.id, tc.id, E.TESTED_BY)
        for obs in observations:
            self.observation(obs)
        for step in steps:
            self.step(step)
        for finding in findings:
            self.finding(finding)
        return self

    def snapshot_kwargs(self) -> dict[str, Any]:
        return {"coverage": {"visited": len(self.tracker.visited),
                             "traversed": len(self.tracker.traversed),
                             "events": self.events}}


def graph_from_run(steps: Iterable[Any] = (), findings: Iterable[Any] = (),
                   observations: Iterable[Any] = (), goals: Iterable[str] = (),
                   name: str = "product") -> tuple[BehaviorGraph, CoverageTracker]:
    """Convenience: one pass over a run's records -> (graph, tracker)."""
    builder = GraphBuilder(name=name).build(steps, findings, observations, goals)
    return builder.graph, builder.tracker
