"""Building the graph from the records the AI engine already produces."""
from ai_engine.graph import EdgeType, GraphBuilder, NodeType, graph_from_run, verb_for
from ai_engine.models import Step


def step(agent_id="agent-1", action_type="click", description="Clicked \"Add to cart\"",
         page_url="https://shop.test/item/1", ok=True, error_code=None, message=None, meta=None):
    return Step(agent_id, action_type, description, page_url, ok, error_code, message, dict(meta or {}))


class TestStepIngest:
    def test_a_click_on_a_page_creates_page_action_and_component(self):
        builder = GraphBuilder(name="shop")
        builder.step(step())
        graph = builder.graph
        assert graph.nodes(NodeType.PAGE)
        assert graph.nodes(NodeType.ACTION)
        assert graph.nodes(NodeType.COMPONENT)
        action = graph.nodes(NodeType.ACTION)[0]
        assert action.id.startswith("action:click:")
        requires = graph.out_edges(action.id, [EdgeType.REQUIRES])
        assert len(requires) == 1

    def test_moving_to_a_new_page_adds_a_navigation_edge(self):
        builder = GraphBuilder()
        builder.step(step(page_url="https://shop.test/item/1"))
        builder.step(step(action_type="navigation", description="Went to cart",
                          page_url="https://shop.test/cart", meta={"navigated": True}))
        pages = builder.graph.node_ids(NodeType.PAGE)
        assert pages == ["page:https-shop-test-cart", "page:https-shop-test-item-1"]
        nav = builder.graph.edges(EdgeType.NAVIGATES_TO)
        assert len(nav) == 1
        assert (nav[0].source, nav[0].target) == ("page:https-shop-test-item-1",
                                                  "page:https-shop-test-cart")
        assert (nav[0].source, nav[0].target, "navigates_to") in builder.tracker.traversed

    def test_failure_records_fails_at_blocks_and_an_error_node(self):
        builder = GraphBuilder()
        builder.step(step(ok=False, error_code="HTTP_500", message="Server error"))
        graph = builder.graph
        errors = graph.nodes(NodeType.ERROR)
        assert len(errors) == 1
        assert errors[0].attributes["code"] == "HTTP_500"
        action = graph.nodes(NodeType.ACTION)[0]
        assert graph.out_edges(action.id, [EdgeType.FAILS_AT])
        assert graph.out_edges(errors[0].id, [EdgeType.BLOCKS])
        assert builder.tracker.failures

    def test_failed_goal_becomes_a_workflow_a_test_case_and_a_blocking_error(self):
        builder = GraphBuilder()
        builder.step(step(action_type="goal_check", description="Could not sign up", ok=False,
                          meta={"kind": "goal", "goal": "create an account"}))
        graph = builder.graph
        workflow = graph.nodes(NodeType.WORKFLOW)[0]
        assert workflow.id == "workflow:create-an-account"
        assert graph.out_edges(workflow.id, [EdgeType.TESTED_BY])
        goal_error = [e for e in graph.nodes(NodeType.ERROR) if "goal" in e.id]
        assert goal_error
        assert graph.out_edges(goal_error[0].id, [EdgeType.BLOCKS])

    def test_successful_finish_marks_the_goal_tested(self):
        builder = GraphBuilder()
        builder.step(step(action_type="agent_finish", description="Finished", ok=True,
                          meta={"goal": "checkout"}))
        graph = builder.graph
        assert "workflow:checkout" in graph.node_ids(NodeType.WORKFLOW)
        assert "test_case:checkout" in builder.tracker.tested

    def test_successful_interaction_that_changes_the_page_triggers_a_state(self):
        builder = GraphBuilder()
        builder.step(step(meta={"changed": True}))
        states = builder.graph.nodes(NodeType.STATE)
        assert len(states) == 1
        action = builder.graph.nodes(NodeType.ACTION)[0]
        assert builder.graph.out_edges(action.id, [EdgeType.TRIGGERS])

    def test_a_plain_dict_step_works_too(self):
        builder = GraphBuilder()
        builder.step({"agent_id": "a", "action_type": "click", "description": "Clicked Pay",
                      "page_url": "https://shop.test/pay", "ok": True, "meta": {}})
        assert builder.graph.nodes(NodeType.PAGE)


class TestFindingsAndObservations:
    def test_finding_attaches_an_error_to_its_page(self):
        builder = GraphBuilder()
        builder.finding({"issue_type": "missing_label", "severity": "high",
                         "description": "The email field has no label",
                         "page_url": "https://shop.test/signup", "agent_id": "agent-1"})
        graph = builder.graph
        errors = graph.nodes(NodeType.ERROR)
        assert errors and errors[0].id.startswith("error:missing-label")
        page = graph.nodes(NodeType.PAGE)[0]
        assert graph.out_edges(page.id, [EdgeType.TRIGGERS])
        assert errors[0].attributes["severity"] == "high"

    def test_observation_records_links_as_navigation_edges(self):
        builder = GraphBuilder()
        builder.observation({
            "url": "https://shop.test/",
            "title": "Home",
            "links": [{"text": "Cart", "href": "/cart"}, {"text": "Help", "href": "https://help.test/"}],
            "forms": [{"index": 0, "field_count": 3}],
        })
        graph = builder.graph
        assert len(graph.edges(EdgeType.NAVIGATES_TO)) == 2
        assert graph.nodes(NodeType.COMPONENT)
        assert graph.get("page:https-shop-test-cart") is not None

    def test_friction_links_a_page_to_a_persona(self):
        builder = GraphBuilder()
        builder.friction("https://shop.test/checkout", "price-sensitive", reason="no total shown")
        graph = builder.graph
        persona = graph.nodes(NodeType.PERSONA)[0]
        assert persona.id == "persona:price-sensitive"
        affects = graph.in_edges(persona.id, [EdgeType.AFFECTS])
        assert affects and affects[0].attributes["reason"] == "no total shown"


class TestRunLevelHelpers:
    def test_graph_from_run_returns_graph_and_tracker(self):
        steps = [
            step(page_url="https://shop.test/"),
            step(action_type="navigation", page_url="https://shop.test/cart"),
            step(ok=False, error_code="HTTP_404", page_url="https://shop.test/cart"),
        ]
        graph, tracker = graph_from_run(steps, goals=["buy an item"])
        assert graph.nodes(NodeType.PAGE)
        assert "workflow:buy-an-item" in graph.node_ids(NodeType.WORKFLOW)
        assert tracker.visited
        assert tracker.traces["agent-1"]

    def test_verb_mapping_is_stable(self):
        assert verb_for("form_submit") == "submit"
        assert verb_for("agent_finish") == "finish"
        assert verb_for("goal_check") == "check-goal"
        assert verb_for("something_new") == "something-new"

    def test_snapshot_kwargs_counts_events(self):
        builder = GraphBuilder()
        builder.step(step())
        builder.step(step(page_url="https://shop.test/cart"))
        info = builder.snapshot_kwargs()
        assert info["coverage"]["events"] == 2
