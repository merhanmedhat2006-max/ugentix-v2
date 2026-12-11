"""AI Engine tests: pure logic + a real headless Chromium run against tests/sample_site.py (needs: playwright install chromium)."""
import unittest

from ai_engine.detector import IssueDetector
from ai_engine.engine import improvement_plan
from ai_engine.report import group_findings
from ai_engine.agents.goal_oriented import keywords
from ai_engine.models import PageCheck, Step
from ai_engine.security import UnsafeTarget, check_url

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        p.chromium.launch().close()
    HAVE_BROWSER = True
except Exception:  # pragma: no cover
    HAVE_BROWSER = False


class Sink:
    def __init__(self):
        self.actions, self.issues, self.metrics, self.feedback_items, self.status, self.summary = [], [], [], [], {}, None

    def agent_status(self, a, s): self.status[a] = s
    def action(self, agent_id, action_type, description, page_url, result, error_info=None):
        self.actions.append((agent_id, action_type, description, page_url, result, error_info))
    def issue(self, t, d, sev, url, agent, code="", params=None):
        self.issues.append((t, d, sev, url, agent)); return f"issue_{len(self.issues)}"
    def metric(self, n, v, u): self.metrics.append((n, v, u))
    def feedback(self, agent_id, t, d, ids=None, rec=None): self.feedback_items.append((agent_id, t, d, ids, rec))
    def report(self, summary): self.summary = summary


class LogicTests(unittest.TestCase):
    def test_ssrf_guard(self):
        for bad in ("http://127.0.0.1:8000", "http://localhost/x", "http://10.0.0.5", "http://169.254.169.254/latest", "ftp://example.com"):
            with self.assertRaises(UnsafeTarget, msg=bad):
                check_url(bad)
        check_url("http://127.0.0.1:8000", allow_private=True)

    def test_browser_guard_blocks_private_subrequests_and_redirect_targets(self):
        from ai_engine.browser import BrowserSession
        class Route:
            def __init__(self, url): self.request = type("R", (), {"url": url})(); self.result = None
            def continue_(self): self.result = "continue"
            def abort(self, why): self.result = "abort"
        b = BrowserSession(allow_private=False)
        for url in ("http://169.254.169.254/latest/meta-data", "http://127.0.0.1:8000/api", "http://10.1.2.3/", "http://[::1]/"):
            r = Route(url); b._guard(r); self.assertEqual(r.result, "abort", url)
        r = Route("http://93.184.216.34/"); b._guard(r); self.assertEqual(r.result, "continue")  # public IP literal

    def test_risky_and_sensitive_detection(self):
        from ai_engine.safety import is_risky, is_sensitive_input
        self.assertTrue(is_risky({"text": "Buy now"}) and is_risky({"text": "x", "href": "/account/logout"}))
        self.assertFalse(is_risky({"text": "Contact us", "href": "/contact"}))
        self.assertTrue(is_sensitive_input({"type": "password"}) and is_sensitive_input({"type": "text", "name": "card_number"}))

    def test_goal_keywords(self):
        self.assertIn("contact", keywords("Locate the contact page"))
        self.assertIn("log in", keywords("Sign in to my account"))

    def test_detector_repeated_failures_and_dedupe(self):
        steps = [Step("a", "click", "Clicked X", "http://s/", False, "NO_VISIBLE_CHANGE") for _ in range(3)]
        d = IssueDetector()
        out = d.analyze("a", steps, [PageCheck("a", "missing_title", "http://s/")])
        types = {f.issue_type for f in out}
        self.assertEqual(types, {"repeated_failure", "accessibility"})
        self.assertEqual(d.analyze("a", steps, [PageCheck("a", "missing_title", "http://s/")]), [])  # deduped

    def test_detector_goal_and_broken_link(self):
        steps = [Step("a", "goal_check", "Goal x", "http://s/", False, "GOAL_NOT_COMPLETED", "nope", {"kind": "goal", "goal": "x"}),
                 Step("a", "navigation", "Followed", "http://s/gone", False, "HTTP_404", "404", {"found_on": "Found on http://s/."})]
        types = {f.issue_type for f in IssueDetector().analyze("a", steps, [])}
        self.assertEqual(types, {"incomplete_goal", "broken_link"})


@unittest.skipUnless(HAVE_BROWSER, "Playwright Chromium not installed")
class PlanUnitTests(unittest.TestCase):
    """The plan and the report must count the same unit: a finding, never an issue row."""

    @staticmethod
    def _issues():
        # The same mixed-content block seen on 24 pages, plus a label defect seen twice: 2 findings, 26 rows.
        rows = []
        for n in range(24):
            rows.append({"issue_id": f"issue_mc{n}", "issue_type": "functional", "severity": "high",
                         "description": f"Resource request failed on https://example.test/page{n} (mixed content)",
                         "page_url": f"https://example.test/page{n}", "related_agents": ["explorer"],
                         "code": "mixed_content", "params": {}})
        for n in range(2):
            rows.append({"issue_id": f"issue_lb{n}", "issue_type": "accessibility", "severity": "medium",
                         "description": "Input has no accessible name", "page_url": "https://example.test/form",
                         "related_agents": ["accessibility"], "code": "missing_label", "params": {}})
        return rows

    def test_plan_counts_findings_not_issue_rows(self):
        issues = self._issues()
        findings = group_findings(issues)
        plan = improvement_plan(issues, {}, 40)
        covered = sum(len(item["defects"]) for item in plan["items"])
        self.assertEqual(len(findings), 2)
        self.assertEqual(len(issues), 26)
        self.assertEqual(covered, len(findings))
        titles = " ".join(item["title"] for item in plan["items"])
        self.assertNotIn("(24)", titles)
        self.assertNotIn("(26)", titles)
        for item in plan["items"]:
            self.assertEqual(item["title"].count(f"({len(item['defects'])})"), 1)


class EngineE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests import sample_site
        cls.srv, cls.url = sample_site.start()
        cls.hits = sample_site.Handler.hits

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def run_engine(self, goals, agents=("ExplorerAgent", "GoalOrientedAgent", "FrustratedAgent", "AccessibilityAgent"), **settings):
        from ai_engine import RealEngine
        sink = Sink()
        cfg = {"test_id": "test_x", "target_url": self.url, "testing_goals": goals, "simulation_settings": {"step_delay_ms": 0, **settings},
               "selected_agents": [{"agent_id": f"agent_{i}", "agent_type": t, "agent_settings": {}, "enabled": True} for i, t in enumerate(agents)]}
        RealEngine(allow_private=True).run(cfg, sink, lambda: False)
        return sink

    def test_all_four_agents_find_the_known_defects(self):
        s = self.run_engine(["Locate the contact page", "Find the pricing page"])
        self.assertEqual(set(s.status.values()), {"finished"})
        types = {i[0] for i in s.issues}
        for expected in ("broken_link", "missing_label", "incomplete_goal", "navigation", "accessibility", "repeated_failure", "functional"):
            self.assertIn(expected, types, types)
        descs = " ".join(i[1] for i in s.issues)
        self.assertIn("pricing", descs.lower())          # the unreachable goal is reported
        self.assertNotIn("contact page", descs.lower())  # the reachable goal is not
        self.assertTrue(any(a[1] == "keyboard_navigation" for a in s.actions))
        names = {m[0] for m in s.metrics}
        self.assertTrue({"page_load_time", "time_to_first_byte", "total_actions", "success_rate"} <= names)
        self.assertGreaterEqual(len(s.feedback_items), 4)
        self.assertTrue(0 <= s.summary["health_score"] < 100)
        self.assertNotIn("POST /send", self.hits)        # forms are not submitted by default
        self.assertNotIn("/logout", self.hits)           # risky links are never opened
        desc = " ".join(a[2] for a in s.actions)
        self.assertNotIn("Buy now", desc)                # risky buttons are never clicked
        self.assertNotIn('"Password"', desc)             # credentials are never typed

    def test_stop_flag_stops_quickly(self):
        from ai_engine import RealEngine
        sink = Sink()
        cfg = {"test_id": "t", "target_url": self.url, "testing_goals": [], "simulation_settings": {"step_delay_ms": 0},
               "selected_agents": [{"agent_id": "a1", "agent_type": "ExplorerAgent", "agent_settings": {}, "enabled": True},
                                   {"agent_id": "a2", "agent_type": "AccessibilityAgent", "agent_settings": {}, "enabled": True}]}
        RealEngine(allow_private=True).run(cfg, sink, lambda: True)
        self.assertEqual(set(sink.status.values()), {"stopped"})

    def test_step_limit_ends_run_as_completed_with_a_note(self):
        s = self.run_engine([], max_steps=10)
        self.assertLessEqual(len(s.actions), 12)
        self.assertTrue(any("limit of 10 steps" in n for n in s.summary["notes"]), s.summary["notes"])

    def test_settings_are_clamped(self):
        from ai_engine.engine import sanitize_settings
        out = sanitize_settings({"max_pages": 9999, "step_delay_ms": -5, "max_tabs": "x", "submit_forms": "yes", "max_steps": 10**9})
        self.assertEqual((out["max_pages"], out["step_delay_ms"], out["submit_forms"], out["max_steps"]), (20, 0, False, 1000))
        self.assertEqual(out["max_tabs"], 25)

    def test_private_target_blocked_by_default(self):
        from ai_engine import RealEngine
        with self.assertRaises(UnsafeTarget):
            RealEngine(allow_private=False).run({"test_id": "t", "target_url": self.url, "selected_agents": []}, Sink(), lambda: False)


if __name__ == "__main__":
    unittest.main()
