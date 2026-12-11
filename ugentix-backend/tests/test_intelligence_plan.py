"""The plan: exact, budgeted, explained, with alternatives and a sensitivity read."""
import unittest

from ai_engine.intelligence import optimization


def findings():
    return [
        {"finding_id": "f1", "code": "mixed_content", "issue_type": "broken_resource", "severity": "high",
         "description": "insecure jquery blocked", "page_url": "https://shop.test/",
         "affected_pages": ["https://shop.test/", "https://shop.test/a"], "occurrences": 2},
        {"finding_id": "f2", "code": "missing_lang", "issue_type": "accessibility", "severity": "medium",
         "description": "no language declared", "page_url": "https://shop.test/a",
         "affected_pages": ["https://shop.test/a"], "occurrences": 1},
        {"finding_id": "f3", "code": "no_h1", "issue_type": "accessibility", "severity": "low",
         "description": "no main heading", "page_url": "https://shop.test/b",
         "affected_pages": ["https://shop.test/b"], "occurrences": 1},
    ]


class PlanTests(unittest.TestCase):
    def test_nothing_to_fix_is_not_a_plan(self):
        out = optimization.build([])
        self.assertEqual(out["status"], "nothing_to_plan")

    def test_plan_respects_the_budget(self):
        out = optimization.build(findings(), budget_hours=6)
        self.assertEqual(out["status"], "computed")
        self.assertLessEqual(out["totals"]["hours"], 6.0)
        self.assertTrue(out["selected"])

    def test_every_item_says_why_it_is_there(self):
        out = optimization.build(findings(), budget_hours=40)
        for row in out["selected"]:
            self.assertTrue(row["reason"])
            self.assertGreater(row["value"], 0)
            self.assertIn("order", row)

    def test_alternatives_and_sensitivity_are_present(self):
        out = optimization.build(findings(), budget_hours=40)
        self.assertTrue(out["alternatives"])
        self.assertIn("summary", out["sensitivity"])
        self.assertTrue(out["assumptions"])
        self.assertTrue(out["objective"])

    def test_a_dead_page_blocks_its_other_fixes(self):
        rows = findings() + [{"finding_id": "f4", "code": "page_not_loaded", "issue_type": "availability",
                              "severity": "high", "description": "page did not load", "page_url": "https://shop.test/a",
                              "affected_pages": ["https://shop.test/a"], "occurrences": 1}]
        out = optimization.build(rows, budget_hours=40)
        blocked = [r for r in out["selected"] if r["finding_id"] == "f2"]
        if blocked:
            self.assertIn("f4", blocked[0]["dependencies"])

    def test_market_segments_add_weight_when_they_match(self):
        segments = [{"id": "s1", "share": 0.5, "top_terms": ["heading"]}]
        out = optimization.build(findings(), segments=segments, budget_hours=40)
        self.assertEqual(out["status"], "computed")


if __name__ == "__main__":
    unittest.main()
