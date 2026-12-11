"""Prioritisation: what to explore next, and why."""
from ai_engine.graph import (
    BehaviorGraph,
    CoverageTracker,
    EdgeType,
    NodeType,
    explain,
    next_target,
    rank_candidates,
)


def graph_with_work():
    graph = BehaviorGraph(name="shop")
    home = graph.add_page("https://shop.test/", title="Home")
    shop = graph.add_page("https://shop.test/shop")
    cart = graph.add_page("https://shop.test/cart")
    checkout = graph.add_node(NodeType.WORKFLOW, "checkout", label="checkout")
    error = graph.add_node(NodeType.ERROR, "http-500", label="HTTP_500")
    persona = graph.add_node(NodeType.PERSONA, "impatient", label="impatient")
    graph.add_edge(home.id, shop.id, EdgeType.NAVIGATES_TO)
    graph.add_edge(shop.id, cart.id, EdgeType.NAVIGATES_TO)
    graph.add_edge(cart.id, checkout.id, EdgeType.TRIGGERS)
    graph.add_edge(cart.id, error.id, EdgeType.TRIGGERS)
    graph.add_edge(error.id, checkout.id, EdgeType.BLOCKS)
    graph.add_edge(cart.id, persona.id, EdgeType.AFFECTS)
    return graph, {"home": home, "shop": shop, "cart": cart,
                   "checkout": checkout, "error": error, "persona": persona}


class TestRanking:
    def test_unvisited_workflow_outranks_a_visited_page(self):
        graph, nodes = graph_with_work()
        tracker = CoverageTracker()
        tracker.visit(nodes["home"].id)
        tracker.visit(nodes["shop"].id)
        ranked = rank_candidates(graph, tracker)
        ids = [c.node for c in ranked]
        assert ids.index(nodes["checkout"].id) < ids.index(nodes["cart"].id)

    def test_tested_nodes_are_dropped_unless_asked_for(self):
        graph, nodes = graph_with_work()
        tracker = CoverageTracker()
        for node in graph.nodes():
            tracker.test(node.id)
        assert rank_candidates(graph, tracker) == []
        assert rank_candidates(graph, tracker, include_tested=True)

    def test_a_page_with_failures_scores_higher_than_a_clean_one(self):
        graph = BehaviorGraph()
        clean = graph.add_page("https://shop.test/clean")
        broken = graph.add_page("https://shop.test/broken")
        err = graph.add_node(NodeType.ERROR, "http-500")
        graph.add_edge(broken.id, err.id, EdgeType.TRIGGERS)
        graph.add_edge(err.id, broken.id, EdgeType.BLOCKS)
        ranked = {c.node: c for c in rank_candidates(graph, CoverageTracker())}
        assert ranked[broken.id].score > ranked[clean.id].score
        assert ranked[broken.id].factors["error_pressure"] > 1.0

    def test_persona_weight_lifts_a_page(self):
        graph, nodes = graph_with_work()
        plain = rank_candidates(graph, CoverageTracker())
        lifted = rank_candidates(graph, CoverageTracker(), persona_weights={"impatient": 3.0})
        plain_score = {c.node: c.score for c in plain}[nodes["cart"].id]
        lifted_score = {c.node: c.score for c in lifted}[nodes["cart"].id]
        assert lifted_score > plain_score

    def test_ranking_is_deterministic(self):
        graph, _ = graph_with_work()
        one = [c.to_dict() for c in rank_candidates(graph, CoverageTracker())]
        two = [c.to_dict() for c in rank_candidates(graph, CoverageTracker())]
        assert one == two

    def test_scores_are_sorted_and_factors_explained(self):
        graph, _ = graph_with_work()
        ranked = rank_candidates(graph, CoverageTracker(), top_n=5)
        assert [c.score for c in ranked] == sorted((c.score for c in ranked), reverse=True)
        assert all(c.reason for c in ranked)
        assert set(ranked[0].factors) == {"type_weight", "novelty", "proximity", "centrality",
                                          "error_pressure", "persona_affinity", "failure_history"}

    def test_next_target_and_explain(self):
        graph, nodes = graph_with_work()
        tracker = CoverageTracker()
        target = next_target(graph, tracker)
        assert target is not None
        assert target.node in graph.node_ids()
        assert "score" in explain([target])

    def test_next_target_is_none_when_everything_is_tested(self):
        graph, _ = graph_with_work()
        tracker = CoverageTracker()
        for node in graph.nodes():
            tracker.test(node.id)
        assert next_target(graph, tracker) is None
        assert explain([]) == "nothing left to explore"
