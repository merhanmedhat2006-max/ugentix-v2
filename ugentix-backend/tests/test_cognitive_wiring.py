"""Tests for the wiring between a run and the three new packages.

No browser and no network: every test here exercises the seam (persona choice, scoring, attribution, report
sections, the database columns), not the site under test. The browser-level proof lives in test_engine.py and
test_llm.py, which now run through this same seam.
"""
import unittest

from ai_engine.cognitive import PERSONA_SPECIFIC, UNIVERSAL, AgentRun, compare_runs
from ai_engine.cognitive_bridge import (CognitiveAgent, compare, page_dict, persona_for_agent, persona_matrix)
from ai_engine.detector import Finding, IssueDetector, defect_key
from tests._doubles.stub_llm import stub_client
from ai_engine.llm.decider import LLMDecider
from ai_engine.llm.prompts import persona_for
from ai_engine.models import Observation, PageCheck
from ai_engine.report import build_report

PRICE_PAGE = {
    "url": "https://shop.example/pricing", "title": "Plans", "text": "Contact us for a quote about your plan.",
    "headings": [1], "links": [{"text": "Contact us", "href": "https://shop.example/contact"},
                               {"text": "About", "href": "https://shop.example/about"}],
    "buttons": [], "inputs": [], "forms": [], "unnamed_controls": [], "unlabeled_inputs": [], "load_ms": 700,
}


def obs_from(page: dict) -> Observation:
    return Observation(url=page["url"], title=page["title"], text=page["text"],
                       links=[{**l, "i": i, "name": ""} for i, l in enumerate(page["links"])],
                       headings=page["headings"])


class PersonaChoiceTests(unittest.TestCase):
    def test_each_agent_type_gets_its_persona(self):
        self.assertEqual(persona_for_agent("GoalOrientedAgent").id, "price_seeker")
        self.assertEqual(persona_for_agent("ExplorerAgent").id, "explorer")
        self.assertEqual(persona_for_agent("AccessibilityAgent").id, "keyboard_user")
        self.assertEqual(persona_for_agent("FrustratedAgent").id, "clutter_lost")

    def test_an_explicit_persona_id_wins(self):
        self.assertEqual(persona_for_agent("GoalOrientedAgent", {"persona_id": "trust_guardian"}).id, "trust_guardian")

    def test_an_unknown_persona_id_falls_back_instead_of_crashing(self):
        self.assertEqual(persona_for_agent("ExplorerAgent", {"persona_id": "nope"}).id, "explorer")

    def test_the_five_personas_ship_with_the_package(self):
        self.assertEqual(sorted(persona_matrix().ids),
                         ["clutter_lost", "explorer", "keyboard_user", "price_seeker", "trust_guardian"])


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.agent = CognitiveAgent("a1", "GoalOrientedAgent")
        self.obs = obs_from(PRICE_PAGE)
        self.options = [{"id": "0", "action": "click", "label": "Contact us", "rating": 0.8},
                        {"id": "1", "action": "click", "label": "About", "rating": 0.7}]

    def test_every_step_is_scored_and_recorded(self):
        chosen, event = self.agent.choose(self.obs, self.options, step=1)
        self.assertIsNotNone(event)
        self.assertEqual(event.persona_id, "price_seeker")
        self.assertEqual(set(event.option_scores), {"0", "1"})
        self.assertIn(event.chosen, {"0", "1"})
        self.assertAlmostEqual(sum(event.weights.values()), 1.0, places=6)
        self.assertEqual(self.agent.run.steps, 1)

    def test_the_models_rating_narrows_the_field_and_the_arithmetic_decides(self):
        options = [{"id": "0", "action": "click", "label": "Contact us", "rating": 0.9},
                   {"id": "1", "action": "click", "label": "About", "rating": 0.2}]
        chosen, event = self.agent.choose(self.obs, options, step=1)
        # 0.2 is more than RATING_BAND below 0.9, so only the first option was scored at all
        self.assertEqual(set(event.option_scores), {"0"})
        self.assertEqual(chosen["id"], "0")

    def test_beliefs_move_when_the_page_shows_its_price_or_hides_it(self):
        before = self.agent.state.probabilities()["price_transparency"]
        self.agent.choose(self.obs, self.options, step=1)
        after = self.agent.state.probabilities()["price_transparency"]
        self.assertLess(after, before)          # a pricing page with no price is evidence against this site

    def test_a_persona_gives_up_but_not_before_it_has_looked(self):
        first, event1 = self.agent.choose(self.obs, self.options, step=1)
        self.assertFalse(event1.surrendered)    # too early to walk out
        _, event3 = self.agent.choose(self.obs, self.options, step=3)
        self.assertTrue(event3.surrendered)     # the price hunter will not fill in a form to learn the price
        self.assertEqual(event3.surrender_reason, "below_threshold")
        self.assertTrue(self.agent.run.surrendered)

    def test_a_failed_control_is_recorded_as_friction(self):
        self.agent.choose(self.obs, self.options, step=1)
        self.agent.note_result(False)
        self.assertTrue(any(f.kind == "failed_action" for f in self.agent.run.events[-1].frictions))

    def test_the_explorer_does_not_give_up_where_the_price_hunter_does(self):
        explorer = CognitiveAgent("a2", "ExplorerAgent")
        _, event = explorer.choose(self.obs, self.options, step=3)
        self.assertFalse(event.surrendered)


class DeciderReplyTests(unittest.TestCase):
    def setUp(self):
        self.d = LLMDecider(stub_client(), "ExplorerAgent", persona_for("ExplorerAgent"), "http://shop.example/")
        self.elements = [{"id": 1, "kind": "link", "text": "Pricing", "href": "http://shop.example/pricing"},
                         {"id": 2, "kind": "button", "text": "Buy now", "risky": True},
                         {"id": 3, "kind": "input", "type": "password", "text": "Password", "sensitive": True}]

    def test_several_options_one_review_one_reply(self):
        reply = self.d.build_reply({"options": [{"action": "click", "target": 1, "rating": 0.9, "thought": "pricing"},
                                                {"action": "scroll", "rating": 0.4}],
                                    "findings": [{"issue_type": "usability", "severity": "low", "text": "No prices shown."}]},
                                   self.elements)
        self.assertEqual([d.action for d in reply.decisions], ["click", "scroll"])
        self.assertEqual(reply.chosen.target, 1)
        self.assertEqual(reply.findings[0]["issue_type"], "usability")
        self.assertEqual(reply.decisions[0].label, "Pricing")

    def test_a_risky_or_credential_option_is_dropped_not_executed(self):
        reply = self.d.build_reply({"options": [{"action": "click", "target": 2, "rating": 0.9},
                                                {"action": "fill", "target": 3, "value": "hunter2", "rating": 0.8},
                                                {"action": "scroll", "rating": 0.3}]}, self.elements)
        self.assertEqual([d.action for d in reply.decisions], ["scroll"])
        self.assertEqual(len(reply.blocked), 2)

    def test_the_old_single_action_reply_still_works(self):
        reply = self.d.build_reply({"action": "click", "target": 1, "thought": "go"}, self.elements)
        self.assertEqual(reply.chosen.action, "click")
        self.assertEqual(reply.chosen.target, 1)

    def test_finish_ends_the_turn(self):
        reply = self.d.build_reply({"finish": {"success": False, "reason": "nothing left"}, "options": []}, self.elements)
        self.assertEqual(reply.chosen.action, "finish")
        self.assertFalse(reply.chosen.success)

    def test_the_whole_reply_comes_from_one_model_call(self):
        client = stub_client()
        d = LLMDecider(client, "ExplorerAgent", persona_for("ExplorerAgent"), "http://shop.example/")
        state = {"elements": self.elements, "page": {"url": "http://shop.example/", "text": "hello"},
                 "step": 1, "visited_pages": []}
        reply = d.propose("explore", state)
        self.assertIsNotNone(reply)
        self.assertEqual(client.calls, 1)


class AttributionTests(unittest.TestCase):
    def test_two_agents_hit_one_defect_and_both_keep_their_name(self):
        detector = IssueDetector()
        check = PageCheck("a1", "missing_title", "http://shop.example/")
        new, touched = detector.analyze_all("a1", [], [check])
        self.assertEqual(len(new), 1)
        new2, touched2 = detector.analyze_all("a2", [], [PageCheck("a2", "missing_title", "http://shop.example/")])
        self.assertEqual(new2, [])                       # one issue, not two rows
        self.assertEqual(touched2[0].attributed_to, ["a1", "a2"])  # but both agents are on it

    def test_the_same_agent_does_not_report_the_same_defect_twice(self):
        detector = IssueDetector()
        check = PageCheck("a1", "missing_title", "http://shop.example/")
        detector.analyze("a1", [], [check])
        self.assertEqual(detector.analyze("a1", [], [check]), [])

    def test_a_defect_key_is_stable_for_broken_links(self):
        f1 = Finding("broken_link", "high", "x", "http://s/gone", "a1")
        f2 = Finding("broken_link", "high", "different words", "http://s/gone", "a2")
        self.assertEqual(defect_key(f1), defect_key(f2))


class ReportSectionTests(unittest.TestCase):
    def setUp(self):
        runs = []
        for persona_id, page in (("explorer", "https://s.example/pricing"), ("price_seeker", "https://s.example/pricing")):
            run = AgentRun("a_" + persona_id, persona_id)
            friction = type("F", (), {"kind": "surrender", "feature": "price", "severity": 0.2})()
            run.events = [type("E", (), {"page_url": page, "step": 1, "surrendered": persona_id == "price_seeker",
                                         "frictions": (friction,) if persona_id == "price_seeker" else ()})()]
            runs.append(run)
        self.comparison = compare(runs)

    def test_the_comparison_says_who_a_friction_is_for(self):
        self.assertEqual(self.comparison["counts"][PERSONA_SPECIFIC], 1)
        self.assertEqual(self.comparison["headline_lines"][0].split(" -> ")[1].split(":")[0], PERSONA_SPECIFIC)
        self.assertTrue(self.comparison["surrender_map"]["price_seeker"]["page_url"].endswith("/pricing"))

    def test_the_report_carries_the_section_and_the_per_issue_attribution(self):
        issues = [{"issue_id": "issue_1", "issue_type": "missing_label", "severity": "high", "description": "d",
                   "page_url": "https://s.example/", "related_agent": "a1", "related_agents": ["a1", "a2"]}]
        report = build_report("t1", "completed", issues, [], [], {"a1": []}, ["https://s.example/"], [], comparison=self.comparison)
        summary = report["summary"]
        self.assertEqual(summary["persona_comparison"]["counts"][PERSONA_SPECIFIC], 1)
        self.assertEqual(summary["issues_by_agent"], {"a1": ["issue_1"], "a2": ["issue_1"]})
        self.assertEqual(report["detected_issues"][0]["related_agents"], ["a1", "a2"])

    def test_a_run_without_personas_has_an_empty_section_not_a_missing_key(self):
        report = build_report("t2", "completed", [], [], [], {}, [], [])
        self.assertEqual(report["summary"]["persona_comparison"], {})
        self.assertEqual(report["summary"]["issues_by_agent"], {})


class DatabaseColumnTests(unittest.TestCase):
    def test_the_manual_migration_adds_the_new_columns_to_an_old_database(self):
        import tempfile, os
        from sqlalchemy import create_engine, inspect, text
        import app.database as database

        path = os.path.join(tempfile.mkdtemp(), "old.db")
        old = create_engine(f"sqlite:///{path}")
        with old.begin() as conn:  # a database from before this increment
            conn.execute(text("CREATE TABLE simulations (simulation_id VARCHAR(40) PRIMARY KEY)"))
            conn.execute(text("CREATE TABLE issues (issue_id VARCHAR(40) PRIMARY KEY)"))
        old.dispose()

        fresh = create_engine(f"sqlite:///{path}")
        original, database.engine = database.engine, fresh
        try:
            database._add_missing_columns()
            database._add_missing_columns()  # idempotent: a second start must not fail
            sim_cols = {c["name"] for c in inspect(fresh).get_columns("simulations")}
            issue_cols = {c["name"] for c in inspect(fresh).get_columns("issues")}
        finally:
            database.engine = original
            fresh.dispose()
        self.assertTrue({"report_summary", "agent_events", "persona_comparison"} <= sim_cols)
        self.assertIn("related_agents", issue_cols)


class PageFactsTests(unittest.TestCase):
    def test_the_page_dict_carries_what_the_features_read(self):
        page = page_dict(obs_from(PRICE_PAGE), load_ms=900)
        self.assertEqual(page["load_ms"], 900)
        self.assertTrue(page["links"] and page["headings"] == [1])


if __name__ == "__main__":
    unittest.main()
