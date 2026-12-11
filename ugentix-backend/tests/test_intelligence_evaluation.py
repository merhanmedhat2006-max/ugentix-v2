"""The evaluation harness: three configurations, real numbers, no ground truth invented."""
import unittest

from ai_engine.intelligence import evaluation


def sample_run():
    pages = ["http://127.0.0.1:8765/", "http://127.0.0.1:8765/products", "http://127.0.0.1:8765/contact"]
    steps = [{"agent_id": "a1", "action_type": "goto", "description": "Open", "page_url": p, "ok": True} for p in pages]
    findings = [
        {"finding_id": "f1", "code": "missing_lang", "issue_type": "accessibility", "severity": "medium",
         "description": "no lang", "page_url": pages[0], "affected_pages": [pages[0]], "occurrences": 1},
        {"finding_id": "f2", "code": "script_errors", "issue_type": "console_error", "severity": "high",
         "description": "script error", "page_url": pages[1], "affected_pages": [pages[1]], "occurrences": 1},
    ]
    return pages, findings, steps


class EvaluationTests(unittest.TestCase):
    def test_three_configurations_are_compared(self):
        pages, findings, steps = sample_run()
        out = evaluation.run(pages, findings, steps, target_url="http://127.0.0.1:8765/")
        names = [c["name"] for c in out["configurations"]]
        self.assertEqual(names, ["detector_only", "graph_guided", "full_market"])
        self.assertEqual(len(out["ablation"]), 2)

    def test_ground_truth_is_counted_for_the_sample_site(self):
        pages, findings, steps = sample_run()
        out = evaluation.run(pages, findings, steps, target_url="http://127.0.0.1:8765/")
        truth = out["ground_truth"]
        self.assertTrue(truth["available"])
        self.assertGreater(truth["total"], 0)
        self.assertTrue(truth["matched"])
        self.assertIsNotNone(out["configurations"][0]["metrics"]["recall"])

    def test_no_ground_truth_means_no_recall_number(self):
        pages, findings, steps = sample_run()
        out = evaluation.run(pages, findings, steps, target_url="https://live.example/")
        self.assertFalse(out["ground_truth"]["available"])
        self.assertIsNone(out["configurations"][0]["metrics"]["recall"])
        self.assertIsNone(out["configurations"][0]["plan"]["precision_at_5"])

    def test_same_run_same_fingerprint(self):
        pages, findings, steps = sample_run()
        a = evaluation.run(pages, findings, steps, target_url="http://127.0.0.1:8765/")
        b = evaluation.run(pages, findings, steps, target_url="http://127.0.0.1:8765/")
        self.assertEqual(a["fingerprint"], b["fingerprint"])

    def test_limits_say_detection_is_shared(self):
        pages, findings, steps = sample_run()
        out = evaluation.run(pages, findings, steps, target_url="http://127.0.0.1:8765/")
        self.assertTrue(any("detection is shared" in line for line in out["limitations"]))


if __name__ == "__main__":
    unittest.main()
