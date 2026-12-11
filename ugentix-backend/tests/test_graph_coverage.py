"""Coverage tracking, untested-path listing and loop detection."""
import json

from ai_engine.graph import (
    BehaviorGraph,
    CoverageTracker,
    EdgeType,
    NodeType,
    build_report,
    find_cycles,
    tarjan_scc,
    bfs,
)


def shop_graph():
    """home -> shop -> item -> cart, with a checkout goal and a login error."""
    graph = BehaviorGraph(name="shop")
    home = graph.add_page("https://shop.test/", title="Home")
    shop = graph.add_page("https://shop.test/shop")
    item = graph.add_page("https://shop.test/item/1")
    cart = graph.add_page("https://shop.test/cart")
    checkout = graph.add_node(NodeType.WORKFLOW, "checkout", label="checkout")
    login_error = graph.add_node(NodeType.ERROR, "http-401", label="HTTP_401")
    graph.add_edge(home.id, shop.id, EdgeType.NAVIGATES_TO)
    graph.add_edge(shop.id, item.id, EdgeType.NAVIGATES_TO)
    graph.add_edge(item.id, cart.id, EdgeType.NAVIGATES_TO)
    graph.add_edge(cart.id, checkout.id, EdgeType.TRIGGERS)
    graph.add_edge(cart.id, login_error.id, EdgeType.TRIGGERS)
    graph.add_edge(login_error.id, checkout.id, EdgeType.BLOCKS)
    graph.add_edge(checkout.id, graph.add_node(NodeType.TEST_CASE, "checkout").id, EdgeType.TESTED_BY)
    return graph, {"home": home, "shop": shop, "item": item, "cart": cart,
                   "checkout": checkout, "error": login_error}


class TestRatios:
    def test_empty_tracker_reports_zero_and_everything_unvisited(self):
        graph, nodes = shop_graph()
        report = build_report(graph, CoverageTracker())
        assert report.node_ratio == 0.0
        assert report.edge_ratio == 0.0
        assert set(report.unvisited) == set(graph.node_ids())

    def test_partial_walk_reports_ratios_per_type(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        for key in ("home", "shop"):
            tracker.visit(nodes[key].id)
        tracker.traverse(nodes["home"].id, nodes["shop"].id)
        report = build_report(graph, tracker)
        pages = report.by_node_type["page"]
        assert pages["visited"] == 2 and pages["total"] == 4
        assert pages["ratio"] == 0.5
        assert report.by_edge_type["navigates_to"]["traversed"] == 1
        assert 0 < report.node_ratio < 1

    def test_full_walk_is_one_hundred_percent(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        for node in graph.nodes():
            tracker.visit(node.id)
        for edge in graph.edges():
            tracker.traverse(edge.source, edge.target, edge.type)
        report = build_report(graph, tracker)
        assert report.node_ratio == 1.0
        assert report.edge_ratio == 1.0

    def test_unvisited_reachable_is_ordered_by_hops(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        tracker.visit(nodes["home"].id)
        report = build_report(graph, tracker)
        hops = [row["hops"] for row in report.unvisited_reachable]
        assert hops == sorted(hops)
        assert report.unvisited_reachable[0]["node"] == nodes["shop"].id


class TestUntestedPaths:
    def test_unreached_goal_reports_the_first_unvisited_node(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        tracker.visit(nodes["home"].id)
        tracker.traverse(nodes["home"].id, nodes["shop"].id)
        report = build_report(graph, tracker)
        checkout = [p for p in report.untested_paths if p.goal == nodes["checkout"].id][0]
        assert checkout.reason == "unvisited_node"
        assert checkout.gap == nodes["shop"].id
        assert checkout.path[0] == nodes["home"].id
        assert nodes["error"].id in checkout.blocked_by

    def test_visited_but_untraversed_edge_is_named(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        for key in ("home", "shop", "item", "cart", "checkout"):
            tracker.visit(nodes[key].id)
        tracker.traverse(nodes["home"].id, nodes["shop"].id)
        report = build_report(graph, tracker)
        checkout = [p for p in report.untested_paths if p.goal == nodes["checkout"].id][0]
        assert checkout.reason == "untraversed_edge"
        assert "->" in checkout.gap

    def test_goal_reached_but_not_tested(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        for node in graph.nodes():
            tracker.visit(node.id)
        for edge in graph.edges():
            tracker.traverse(edge.source, edge.target, edge.type)
        report = build_report(graph, tracker)
        checkout = [p for p in report.untested_paths if p.goal == nodes["checkout"].id][0]
        assert checkout.reason == "not_tested"

    def test_tested_goal_is_not_listed(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        for node in graph.nodes():
            tracker.visit(node.id)
        for edge in graph.edges():
            tracker.traverse(edge.source, edge.target, edge.type)
        tracker.test(nodes["checkout"].id)
        report = build_report(graph, tracker)
        assert [p for p in report.untested_paths if p.goal == nodes["checkout"].id] == []


class TestLoops:
    def test_observed_loop_from_an_agent_trace(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        tracker.observe_path("agent-1", [nodes["home"].id, nodes["shop"].id,
                                         nodes["home"].id, nodes["shop"].id, nodes["home"].id])
        report = build_report(graph, tracker)
        observed = [loop for loop in report.loops if loop.is_observed]
        assert observed, "a repeated page sequence should be reported as a loop"
        assert observed[0].repeats >= 2
        assert observed[0].agents == ["agent-1"]

    def test_no_loop_for_a_straight_walk(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        tracker.observe_path("agent-1", [nodes["home"].id, nodes["shop"].id, nodes["item"].id])
        report = build_report(graph, tracker)
        assert [loop for loop in report.loops if loop.is_observed] == []

    def test_structural_cycle_is_detected(self):
        graph, nodes = shop_graph()
        graph.add_edge(nodes["cart"].id, nodes["item"].id, EdgeType.NAVIGATES_TO)
        report = build_report(graph, CoverageTracker())
        structural = [loop for loop in report.loops if not loop.is_observed]
        assert structural
        assert set(structural[0].nodes) >= {nodes["item"].id, nodes["cart"].id}

    def test_two_agents_on_the_same_loop_are_both_recorded(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        for agent in ("agent-1", "agent-2"):
            tracker.observe_path(agent, [nodes["shop"].id, nodes["home"].id, nodes["shop"].id])
        report = build_report(graph, tracker)
        loop = [loop for loop in report.loops if loop.is_observed][0]
        assert loop.agents == ["agent-1", "agent-2"]
        assert loop.repeats == 2


class TestAlgorithms:
    def test_tarjan_finds_the_cycle_component(self):
        adj = {"a": ["b"], "b": ["c"], "c": ["a", "d"], "d": []}
        components = tarjan_scc(adj)
        assert ["a", "b", "c"] in components

    def test_find_cycles_is_bounded_and_canonical(self):
        adj = {"a": ["b"], "b": ["a"], "c": ["d"], "d": ["c"]}
        cycles = find_cycles(adj, max_length=4)
        assert len(cycles) == 2
        assert all(cycle[0] == min(cycle) for cycle in cycles)

    def test_bfs_depth(self):
        adj = {"a": ["b"], "b": ["c"], "c": []}
        assert bfs(adj, "a") == {"a": 0, "b": 1, "c": 2}
        assert bfs(adj, "missing") == {}


class TestReportShape:
    def test_summary_and_dict_are_serialisable(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        tracker.observe_path("agent-1", [nodes["home"].id, nodes["shop"].id, nodes["home"].id])
        report = build_report(graph, tracker)
        text = report.summary()
        assert "%" in text
        payload = json.dumps(report.to_dict())
        assert "untested_paths" in payload
        assert report.to_dict()["summary"] == text

    def test_failures_are_carried_into_the_report(self):
        graph, nodes = shop_graph()
        tracker = CoverageTracker()
        tracker.record_failure(nodes["cart"].id, times=3)
        report = build_report(graph, tracker)
        assert report.to_dict()["failures"][nodes["cart"].id] == 3
