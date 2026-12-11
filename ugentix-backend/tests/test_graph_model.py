"""Behaviour graph: ids, node/edge rules, container behaviour, serialisation."""
import pytest

from ai_engine.graph import (
    BehaviorGraph,
    EdgeType,
    InvalidEdge,
    NodeType,
    UnknownNode,
    make_id,
    merge_graphs,
    normalize_url,
    slug,
)


class TestIds:
    def test_normalize_url_removes_cosmetic_differences(self):
        same = [
            "https://Example.com/shop/",
            "https://example.com/shop",
            "https://example.com:443/shop",
            "https://example.com/shop#reviews",
            "https://example.com/shop?b=2&a=1",
        ]
        assert normalize_url(same[0]) == "https://example.com/shop"
        assert normalize_url(same[1]) == "https://example.com/shop"
        assert normalize_url(same[2]) == "https://example.com/shop"
        assert normalize_url(same[3]) == "https://example.com/shop"
        assert normalize_url("https://example.com/shop?a=1&b=2") == normalize_url(same[4])

    def test_normalize_url_keeps_meaningful_differences(self):
        assert normalize_url("https://a.com/x?page=2") != normalize_url("https://a.com/x?page=3")
        assert normalize_url("http://a.com/x") != normalize_url("https://a.com/x")
        assert normalize_url("https://a.com:8080/x") == "https://a.com:8080/x"

    def test_normalize_url_handles_empty_and_bare_hosts(self):
        assert normalize_url("") == ""
        assert normalize_url("example.com/login") == "https://example.com/login"

    def test_slug_and_make_id(self):
        assert slug("Add To Cart!") == "add-to-cart"
        assert slug("   ") == "unknown"
        assert make_id(NodeType.ACTION, "click", "Add to cart") == "action:click:add-to-cart"
        with pytest.raises(ValueError):
            make_id(NodeType.ACTION)


class TestNodes:
    def test_add_node_is_idempotent_and_counts_visits(self):
        graph = BehaviorGraph()
        first = graph.add_node(NodeType.PAGE, "https://a.com/", label="Home")
        second = graph.add_node(NodeType.PAGE, "https://a.com/")
        assert first is second
        assert second.visits == 2
        assert second.first_seen == 1 and second.last_seen == 2
        assert second.label == "Home"
        assert len(graph) == 1

    def test_add_page_normalises_the_url(self):
        graph = BehaviorGraph()
        graph.add_page("https://a.com/shop/?x=1&y=2#top")
        graph.add_page("https://a.com/shop?y=2&x=1")
        assert graph.node_ids(NodeType.PAGE) == ["page:https-a-com-shop-x-1-y-2"]

    def test_nodes_are_sorted_by_id(self):
        graph = BehaviorGraph()
        graph.add_node(NodeType.FEATURE, "zeta")
        graph.add_node(NodeType.FEATURE, "alpha")
        assert [n.id for n in graph.nodes(NodeType.FEATURE)] == ["feature:alpha", "feature:zeta"]

    def test_remove_node_drops_its_edges(self):
        graph = BehaviorGraph()
        a = graph.add_page("https://a.com/")
        b = graph.add_page("https://a.com/b")
        graph.add_edge(a.id, b.id, EdgeType.NAVIGATES_TO)
        graph.remove_node(a.id)
        assert a.id not in graph
        assert graph.edges() == []
        assert graph.predecessors(b.id) == []


class TestEdges:
    def test_valid_edge_is_stored_once_and_counted(self):
        graph = BehaviorGraph()
        a = graph.add_page("https://a.com/")
        b = graph.add_page("https://a.com/b")
        graph.add_edge(a.id, b.id, EdgeType.NAVIGATES_TO)
        edge = graph.add_edge(a.id, b.id, EdgeType.NAVIGATES_TO)
        assert edge.count == 2
        assert len(graph.edges()) == 1
        assert graph.successors(a.id) == [b.id]

    def test_illegal_pair_raises(self):
        graph = BehaviorGraph()
        persona = graph.add_node(NodeType.PERSONA, "impatient")
        page = graph.add_page("https://a.com/")
        with pytest.raises(InvalidEdge):
            graph.add_edge(persona.id, page.id, EdgeType.NAVIGATES_TO)

    def test_edge_to_unknown_node_raises(self):
        graph = BehaviorGraph()
        page = graph.add_page("https://a.com/")
        with pytest.raises(UnknownNode):
            graph.add_edge(page.id, "page:missing", EdgeType.NAVIGATES_TO)

    def test_every_declared_edge_type_has_at_least_one_legal_pair(self):
        from ai_engine.graph.model import EDGE_RULES

        assert set(EDGE_RULES) == set(EdgeType)
        assert all(rules for rules in EDGE_RULES.values())


class TestNavigation:
    def test_adjacency_and_entry_pages(self):
        graph = BehaviorGraph()
        home = graph.add_page("https://a.com/")
        shop = graph.add_page("https://a.com/shop")
        item = graph.add_page("https://a.com/item/1")
        graph.add_edge(home.id, shop.id, EdgeType.NAVIGATES_TO)
        graph.add_edge(shop.id, item.id, EdgeType.NAVIGATES_TO)
        assert graph.entry_pages() == [home.id]
        adj = graph.navigation_adjacency()
        assert adj[home.id] == [shop.id]
        assert graph.out_degree(shop.id) == 1
        assert graph.in_degree(item.id) == 1

    def test_non_navigation_edges_are_excluded_from_adjacency(self):
        graph = BehaviorGraph()
        page = graph.add_page("https://a.com/")
        error = graph.add_node(NodeType.ERROR, "http-404")
        graph.add_edge(page.id, error.id, EdgeType.TRIGGERS)
        assert graph.navigation_adjacency()[page.id] == []


class TestSerialisation:
    def test_roundtrip_preserves_everything(self):
        graph = BehaviorGraph(name="acme", meta={"run": 3})
        page = graph.add_page("https://a.com/", title="Home")
        action = graph.add_node(NodeType.ACTION, "click", "Add to cart", label="Add to cart")
        graph.add_edge(action.id, page.id, EdgeType.NAVIGATES_TO, weight=2.5, attempts=3)
        restored = BehaviorGraph.from_dict(graph.to_dict())
        assert restored.stats() == graph.stats()
        assert restored.get(page.id).label == "Home"
        assert restored.edge(action.id, page.id, EdgeType.NAVIGATES_TO).attributes["attempts"] == 3
        assert restored.meta == {"run": 3}

    def test_json_roundtrip(self):
        graph = BehaviorGraph()
        graph.add_page("https://a.com/")
        again = BehaviorGraph.from_json(graph.to_json())
        assert again.node_ids() == graph.node_ids()

    def test_subgraph_keeps_only_internal_edges(self):
        graph = BehaviorGraph()
        a = graph.add_page("https://a.com/")
        b = graph.add_page("https://a.com/b")
        c = graph.add_page("https://a.com/c")
        graph.add_edge(a.id, b.id, EdgeType.NAVIGATES_TO)
        graph.add_edge(b.id, c.id, EdgeType.NAVIGATES_TO)
        sub = graph.subgraph([a.id, b.id])
        assert set(sub.node_ids()) == {a.id, b.id}
        assert len(sub.edges()) == 1

    def test_merge_graphs_sums_counts(self):
        one, two = BehaviorGraph(), BehaviorGraph()
        for graph in (one, two):
            graph.add_page("https://a.com/")
            other = graph.add_page("https://a.com/b")
            graph.add_edge(graph.node_ids()[0], other.id, EdgeType.NAVIGATES_TO)
        merged = merge_graphs([one, two])
        assert len(merged) == 2
        edge = merged.edges()[0]
        assert edge.count == 2
        assert merged.get(merged.node_ids()[0]).visits == 2

    def test_networkx_roundtrip_when_available(self):
        nx = pytest.importorskip("networkx")
        graph = BehaviorGraph(name="acme")
        a = graph.add_page("https://a.com/")
        b = graph.add_page("https://a.com/b")
        graph.add_edge(a.id, b.id, EdgeType.NAVIGATES_TO, weight=1.5)
        exported = graph.to_networkx()
        assert isinstance(exported, nx.MultiDiGraph)
        assert exported.number_of_nodes() == 2
        back = BehaviorGraph.from_networkx(exported)
        assert back.node_ids() == graph.node_ids()
        assert len(back.edges()) == 1
