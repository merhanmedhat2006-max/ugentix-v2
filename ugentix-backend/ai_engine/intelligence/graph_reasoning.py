"""Reasoning over the product behaviour graph a run actually produced.

Every conclusion here is a measurement on the graph built from the run's own steps, pages and findings. Nothing is
predicted by a model and nothing is invented: each row carries the numbers it was computed from, so a reader can
check it. The graph library is NetworkX; the graph itself comes from ``ai_engine.graph``.
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

import networkx as nx

from ..graph import build_report, graph_from_run
from ..graph.model import EdgeType, NodeType, make_id, normalize_url

SEVERITY_WEIGHT = {"high": 8.0, "medium": 4.0, "low": 1.0}
NOVELTY = {"unvisited": 1.0, "untested": 0.6, "tested": 0.25}


def _risk_by_page(graph) -> dict[str, float]:
    """How much evidence of breakage sits on each page node, from the error nodes the run attached to it."""
    risk: dict[str, float] = {}
    types = {n.id: n.type for n in graph.nodes()}
    for edge in graph.edges(EdgeType.TRIGGERS):
        if types.get(edge.target) is not NodeType.ERROR:
            continue
        err = graph.require(edge.target)
        weight = SEVERITY_WEIGHT.get(str(err.attributes.get("severity") or "medium"), 4.0)
        risk[edge.source] = risk.get(edge.source, 0.0) + weight
    return risk


def pagerank(graph, damping: float = 0.85, iterations: int = 100, tolerance: float = 1e-9) -> dict[str, float]:
    """PageRank by power iteration, in plain Python.

    NetworkX's implementation needs SciPy, which is a large dependency for one number; this keeps the install small
    and the result the same for the graphs a run produces.
    """
    node_ids = [n.id for n in graph.nodes()]
    if not node_ids:
        return {}
    total = len(node_ids)
    out_weight: dict[str, float] = {node_id: 0.0 for node_id in node_ids}
    for edge in graph.edges():
        if edge.source in out_weight:
            out_weight[edge.source] += max(0.0, float(edge.weight or 1.0))
    rank = {node_id: 1.0 / total for node_id in node_ids}
    for _ in range(iterations):
        nxt = {node_id: (1.0 - damping) / total for node_id in node_ids}
        for node_id in node_ids:
            if out_weight.get(node_id, 0.0) == 0.0:
                share = rank[node_id] / total
                for other in node_ids:
                    nxt[other] += damping * share
        for edge in graph.edges():
            weight = max(0.0, float(edge.weight or 1.0))
            total_out = out_weight.get(edge.source, 0.0)
            if total_out > 0 and edge.target in nxt:
                nxt[edge.target] += damping * rank.get(edge.source, 0.0) * (weight / total_out)
        delta = sum(abs(nxt[n] - rank[n]) for n in node_ids)
        rank = nxt
        if delta < tolerance:
            break
    return rank


def _url_map(steps: Sequence[Any], findings: Sequence[Any]) -> dict[str, str]:
    """node id -> the URL it stands for, so a screen can show a page instead of a slug."""
    urls: dict[str, str] = {}
    records = list(steps or []) + list(findings or [])
    for record in records:
        if isinstance(record, dict):
            candidates = [record.get("page_url"), record.get("url")]
            candidates += list(record.get("affected_pages") or [])
        else:
            candidates = [getattr(record, "page_url", None)]
        for url in candidates:
            if url:
                urls[make_id(NodeType.PAGE, normalize_url(str(url)))] = str(url)
    return urls


def _label(node, urls: dict[str, str] | None = None) -> str:
    if node is None:
        return ""
    if urls and node.id in urls:
        return urls[node.id]
    return str(getattr(node, "label", "") or node.id)


def analyse(steps: Sequence[Any] = (), findings: Sequence[Any] = (), goals: Sequence[str] = (),
            name: str = "product", top: int = 6, max_betweenness_nodes: int = 400) -> dict[str, Any]:
    """Build the behaviour graph from the run and reason over it."""
    graph, tracker = graph_from_run(steps, findings, goals=goals, name=name)
    coverage = build_report(graph, tracker)
    if len(graph) == 0:
        return {"status": "empty", "graph": {"nodes": 0, "edges": 0}, "metrics": {}, "priorities": [],
                "impact": [], "coverage": coverage.to_dict(), "explanation": [],
                "limitations": ["the run recorded no steps, so there is no graph to reason over"]}

    digraph = graph.to_networkx()
    undirected = digraph.to_undirected()
    risk = _risk_by_page(graph)
    urls = _url_map(steps, findings)

    def _label(node, _urls=urls):  # noqa: F811 - the run's URL map wins over the bare node id
        if node is None:
            return ""
        return _urls.get(node.id, str(getattr(node, "label", "") or node.id))
    page_ids = [n.id for n in graph.nodes(NodeType.PAGE)]
    types = {n.id: n.type for n in graph.nodes()}

    # Centrality on the whole graph, and separately on the navigation subgraph a visitor can actually walk.
    pagerank_scores = pagerank(graph)
    degree = nx.degree_centrality(undirected) if undirected.number_of_nodes() > 1 else {}
    if 1 < undirected.number_of_nodes() <= max_betweenness_nodes:
        betweenness = nx.betweenness_centrality(undirected)
    else:
        betweenness = nx.betweenness_centrality(undirected, k=min(50, undirected.number_of_nodes())) \
            if undirected.number_of_nodes() > 1 else {}
    nav = graph.navigation_adjacency()
    nav_graph = nx.DiGraph()
    for source, targets in nav.items():
        for target in targets:
            nav_graph.add_edge(source, target)
    nav_undirected = nav_graph.to_undirected()

    try:
        communities = [sorted(c) for c in nx.community.greedy_modularity_communities(undirected)]
    except Exception:
        communities = []
    try:
        articulation = sorted(nx.articulation_points(nav_undirected)) if nav_undirected.number_of_nodes() > 2 else []
    except Exception:
        articulation = []
    try:
        bridges = sorted(nx.bridges(nav_undirected)) if nav_undirected.number_of_nodes() > 1 else []
    except Exception:
        bridges = []

    def rows(scores: dict[str, float], limit: int) -> list[dict]:
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:limit]
        out = []
        for node_id, score in ranked:
            node = graph.get(node_id)
            out.append({"node": node_id, "label": _label(node) if node else node_id,
                        "type": node.type.value if node else "", "score": round(float(score), 4)})
        return out

    # Risk-aware test priority: breakage evidence first, weighted by how central the page is and how little the
    # run already learned there. The factors are returned so the ranking is arguable, not a black box.
    priorities = []
    for page_id in page_ids:
        node = graph.require(page_id)
        page_risk = risk.get(page_id, 0.0)
        centrality = float(degree.get(page_id, 0.0))
        novelty_key = "unvisited" if page_id not in tracker.visited else ("untested" if page_id not in tracker.tested else "tested")
        score = (1.0 + page_risk) * (0.5 + centrality) * NOVELTY[novelty_key]
        priorities.append({
            "node": page_id, "label": _label(node), "score": round(score, 4),
            "factors": {"risk": round(page_risk, 2), "centrality": round(centrality, 4), "novelty": NOVELTY[novelty_key],
                        "state": novelty_key},
            "reason": (f"{int(page_risk)} points of defect evidence on this page, centrality {centrality:.2f}, "
                       f"state {novelty_key}"),
        })
    priorities.sort(key=lambda r: -r["score"])

    # Impact analysis: a fix on a page is felt by every page a visitor can reach from it.
    impact = []
    for row in priorities[:top]:
        if row["node"] not in nav_graph:
            continue
        downstream = nx.descendants(nav_graph, row["node"]) if nav_graph.number_of_nodes() else set()
        impact.append({"page": row["label"], "node": row["node"], "pages_downstream": len(downstream),
                       "downstream": sorted(downstream)[:8],
                       "reason": f"{len(downstream)} page(s) sit behind this one in the visitor's path"})

    explanation = []
    if pagerank_scores:
        top_page = max(pagerank_scores.items(), key=lambda kv: kv[1])
        node = graph.get(top_page[0])
        explanation.append({
            "claim": f"Visitors concentrate on \"{_label(node) if node else top_page[0]}\": it has the highest PageRank "
                     f"({top_page[1]:.3f}) of {digraph.number_of_nodes()} nodes.",
            "basis": {"metric": "pagerank", "value": round(top_page[1], 4), "nodes": digraph.number_of_nodes()},
            "verified": True})
    if articulation:
        names = [(_label(graph.get(n)) if graph.get(n) else n) for n in articulation[:3]]
        explanation.append({
            "claim": f"{len(articulation)} page(s) hold the site together: losing one disconnects the rest "
                     f"({', '.join(names)}).",
            "basis": {"metric": "articulation_points", "count": len(articulation)},
            "verified": True})
    if bridges:
        explanation.append({
            "claim": f"{len(bridges)} navigation link(s) are the only path between two parts of the site, so a broken "
                     f"one strands visitors.",
            "basis": {"metric": "bridges", "count": len(bridges)}, "verified": True})
    if priorities and priorities[0]["factors"]["risk"] > 0:
        explanation.append({
            "claim": f"The page to fix first is \"{priorities[0]['label']}\": {priorities[0]['reason']}.",
            "basis": {"metric": "risk_aware_priority", "factors": priorities[0]["factors"]},
            "verified": True})

    limitations = []
    if len(graph) < 5:
        limitations.append("the graph is small, so centrality and community numbers are indicative only")
    if not page_ids:
        limitations.append("the run recorded no page nodes, so there is nothing to prioritise")
    if articulation and len(articulation) == len(page_ids):
        limitations.append("every page is a cut point, which means the navigation graph is a chain, not a site map")

    return {
        "status": "computed",
        "method": {"library": "networkx", "version": nx.__version__,
                   "pagerank": "power iteration in plain Python (no SciPy needed)",
                   "source": "run steps, pages and findings"},
        "graph": {"nodes": len(graph), "edges": len(graph.edges()),
                  "by_type": {t.value: len(graph.nodes(t)) for t in NodeType if graph.nodes(t)},
                  "entry_pages": [_label(graph.get(p)) if graph.get(p) else p for p in graph.entry_pages()]},
        "metrics": {
            "top_pages": rows({k: v for k, v in pagerank_scores.items() if types.get(k) is NodeType.PAGE}, top),
            "top_pagerank": rows(pagerank_scores, top),
            "top_centrality": rows(degree, top),
            "top_betweenness": rows(betweenness, top),
            "communities": [{"id": i + 1, "size": len(c), "members": [(_label(graph.get(m)) if graph.get(m) else m) for m in c[:6]]}
                            for i, c in enumerate(sorted(communities, key=len, reverse=True)[:4])],
            "articulation_points": [(_label(graph.get(n)) if graph.get(n) else n) for n in articulation[:8]],
            "bridges": [{"from": _label(graph.get(a)) if graph.get(a) else a,
                         "to": _label(graph.get(b)) if graph.get(b) else b} for a, b in bridges[:8]],
        },
        "risk": {"by_page": sorted(({"page": _label(graph.get(k)) if graph.get(k) else k, "points": round(v, 1)}
                                    for k, v in risk.items()), key=lambda r: -r["points"])[:top],
                 "pages_with_defects": len(risk)},
        "priorities": priorities[:top],
        "impact": impact,
        "coverage": coverage.to_dict(),
        "explanation": explanation,
        "limitations": limitations,
    }
