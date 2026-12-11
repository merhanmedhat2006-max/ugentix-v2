"""Graph reasoning over a recorded run: every conclusion must be a measurement with its numbers attached."""
import unittest

from ai_engine.intelligence import graph_reasoning


def run_steps():
    return [
        {"agent_id": "a1", "action_type": "goto", "description": "Open home", "page_url": "https://shop.test/", "ok": True},
        {"agent_id": "a1", "action_type": "click", "description": "Click catalogue", "page_url": "https://shop.test/catalogue", "ok": True},
        {"agent_id": "a1", "action_type": "click", "description": "Click product", "page_url": "https://shop.test/product", "ok": False,
         "error_code": "timeout", "message": "navigation timed out"},
    ]


def findings():
    return [{"finding_id": "f1", "code": "mixed_content", "issue_type": "broken_resource", "severity": "high",
             "description": "insecure script blocked", "page_url": "https://shop.test/catalogue",
             "affected_pages": ["https://shop.test/catalogue"], "occurrences": 1}]


class GraphReasoningTests(unittest.TestCase):
    def test_graph_is_built_from_the_run(self):
        out = graph_reasoning.analyse(run_steps(), findings())
        self.assertEqual(out["status"], "computed")
        self.assertEqual(out["graph"]["by_type"]["page"], 3)
        self.assertEqual(out["graph"]["by_type"]["action"], 3)
        self.assertIn("networkx", out["method"]["library"])

    def test_pages_are_named_by_url_not_slug(self):
        out = graph_reasoning.analyse(run_steps(), findings())
        labels = [row["label"] for row in out["priorities"]]
        self.assertIn("https://shop.test/catalogue", labels)

    def test_defect_evidence_ranks_the_page_first(self):
        out = graph_reasoning.analyse(run_steps(), findings())
        self.assertEqual(out["priorities"][0]["label"], "https://shop.test/catalogue")
        self.assertGreater(out["priorities"][0]["factors"]["risk"], 0)
        self.assertIn("defect evidence", out["priorities"][0]["reason"])

    def test_every_explanation_carries_its_basis(self):
        out = graph_reasoning.analyse(run_steps(), findings())
        self.assertTrue(out["explanation"])
        for row in out["explanation"]:
            self.assertTrue(row["verified"])
            self.assertTrue(row["basis"])
            self.assertTrue(row["claim"])

    def test_impact_counts_downstream_pages(self):
        out = graph_reasoning.analyse(run_steps(), findings())
        home = [row for row in out["impact"] if row["node"].endswith("shop-test")]
        self.assertTrue(home, out["impact"])
        self.assertGreaterEqual(home[0]["pages_downstream"], 1)

    def test_a_chain_of_pages_is_reported(self):
        out = graph_reasoning.analyse(run_steps(), findings())
        self.assertTrue(out["metrics"]["articulation_points"] or out["limitations"])

    def test_empty_run_says_so(self):
        out = graph_reasoning.analyse([], [])
        self.assertEqual(out["status"], "empty")
        self.assertTrue(out["limitations"])


if __name__ == "__main__":
    unittest.main()
