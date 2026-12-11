"""Snapshots: content versioning, restore, diffs and the on-disk store."""
import json

import pytest

from ai_engine.graph import (
    SNAPSHOT_SCHEMA_VERSION,
    BehaviorGraph,
    EdgeType,
    SnapshotStore,
    content_hash,
    diff_snapshots,
    empty_snapshot,
    restore,
    snapshot,
)


def base_graph():
    graph = BehaviorGraph(name="shop")
    home = graph.add_page("https://shop.test/", title="Home")
    cart = graph.add_page("https://shop.test/cart")
    graph.add_edge(home.id, cart.id, EdgeType.NAVIGATES_TO)
    return graph, home, cart


class TestVersioning:
    def test_hash_is_stable_for_the_same_content(self):
        one, _, _ = base_graph()
        two, _, _ = base_graph()
        assert content_hash(one) == content_hash(two)
        assert len(content_hash(one)) == 16

    def test_hash_changes_when_the_graph_changes(self):
        graph, home, cart = base_graph()
        before = content_hash(graph)
        graph.add_edge(cart.id, home.id, EdgeType.NAVIGATES_TO)
        assert content_hash(graph) != before

    def test_hash_ignores_visit_counts_but_snapshot_keeps_them(self):
        graph, home, _ = base_graph()
        first = content_hash(graph)
        graph.add_page("https://shop.test/")   # same page, second sighting
        assert content_hash(graph) == first
        snap = snapshot(graph)
        assert snap["graph"]["nodes"][0]["visits"] == 2

    def test_snapshot_carries_schema_stats_and_coverage(self):
        graph, _, _ = base_graph()
        snap = snapshot(graph, label="run 1", coverage={"node_ratio": 0.5}, run_id="r-1")
        assert snap["schema"] == SNAPSHOT_SCHEMA_VERSION
        assert snap["label"] == "run 1"
        assert snap["run_id"] == "r-1"
        assert snap["coverage"]["node_ratio"] == 0.5
        assert snap["stats"]["nodes"] == 2
        assert json.loads(json.dumps(snap))["version"] == snap["version"]

    def test_restore_rebuilds_the_graph(self):
        graph, _, _ = base_graph()
        restored = restore(snapshot(graph))
        assert restored.node_ids() == graph.node_ids()
        assert len(restored.edges()) == len(graph.edges())

    def test_restore_rejects_an_unknown_schema(self):
        snap = empty_snapshot()
        snap["schema"] = SNAPSHOT_SCHEMA_VERSION + 99
        with pytest.raises(ValueError):
            restore(snap)


class TestDiff:
    def test_identical_snapshots_diff_to_nothing(self):
        graph, _, _ = base_graph()
        diff = diff_snapshots(snapshot(graph), snapshot(graph))
        assert diff.identical
        assert diff.summary() == "no structural change"

    def test_added_nodes_and_edges_are_listed(self):
        graph, home, cart = base_graph()
        before = snapshot(graph)
        item = graph.add_page("https://shop.test/item/1")
        graph.add_edge(cart.id, item.id, EdgeType.NAVIGATES_TO)
        diff = diff_snapshots(before, snapshot(graph))
        assert diff.nodes_added == [item.id]
        assert len(diff.edges_added) == 1
        assert "new node" in diff.summary()

    def test_removed_nodes_are_listed(self):
        graph, home, cart = base_graph()
        before = snapshot(graph)
        graph.remove_node(cart.id)
        diff = diff_snapshots(before, snapshot(graph))
        assert diff.nodes_removed == [cart.id]
        assert diff.edges_removed

    def test_edge_seen_more_often_is_reported(self):
        graph, home, cart = base_graph()
        before = snapshot(graph)
        graph.add_edge(home.id, cart.id, EdgeType.NAVIGATES_TO)
        diff = diff_snapshots(before, snapshot(graph))
        assert diff.edge_counts_changed
        old, new = list(diff.edge_counts_changed.values())[0]
        assert (old, new) == (1, 2)

    def test_coverage_delta_is_computed(self):
        graph, _, _ = base_graph()
        before = snapshot(graph, coverage={"node_ratio": 0.2, "edge_ratio": 0.0})
        after = snapshot(graph, coverage={"node_ratio": 0.7, "edge_ratio": 0.5})
        diff = diff_snapshots(before, after)
        assert diff.coverage_delta["node_ratio"] == pytest.approx(0.5)
        assert diff.to_dict()["coverage_delta"]["edge_ratio"] == pytest.approx(0.5)


class TestStore:
    def test_save_list_latest_and_history(self, tmp_path):
        store = SnapshotStore(str(tmp_path / "snaps"))
        graph, home, cart = base_graph()
        first = store.save(graph, label="first")
        graph.add_edge(cart.id, home.id, EdgeType.NAVIGATES_TO)
        second = store.save(graph, label="second")
        assert first["version"] != second["version"]
        assert len(store.paths()) == 2
        assert store.latest()["version"] == second["version"]
        history = store.history()
        assert [row["label"] for row in history] == ["first", "second"]

    def test_diff_last_two(self, tmp_path):
        store = SnapshotStore(str(tmp_path / "snaps"))
        graph, home, cart = base_graph()
        store.save(graph, label="before")
        graph.add_page("https://shop.test/checkout")
        store.save(graph, label="after")
        diff = store.diff_last_two()
        assert diff is not None and diff.nodes_added == ["page:https-shop-test-checkout"]

    def test_store_is_empty_at_first(self, tmp_path):
        store = SnapshotStore(str(tmp_path / "fresh"))
        assert store.latest() is None
        assert store.diff_last_two() is None

    def test_saved_snapshot_restores(self, tmp_path):
        store = SnapshotStore(str(tmp_path / "snaps"))
        graph, _, _ = base_graph()
        saved = store.save(graph)
        assert restore(store.load(saved["path"])).node_ids() == graph.node_ids()
