"""Action selection: deterministic, explainable, and honest about not being trained."""
import unittest

from ai_engine.intelligence import adaptive

COVERAGE = {"unvisited_reachable": [{"node": "https://shop.test/pricing", "hops": 1, "type": "page"},
                                    {"node": "https://shop.test/docs", "hops": 2, "type": "page"}]}


class AdaptiveTests(unittest.TestCase):
    def test_unvisited_page_is_chosen_first(self):
        out = adaptive.decide(COVERAGE, [], budget_left_minutes=5, max_steps=1)
        self.assertEqual(out["decisions"][0]["action"], "explore")
        self.assertEqual(out["decisions"][0]["target"], "https://shop.test/pricing")

    def test_same_state_same_choice(self):
        a = adaptive.decide(COVERAGE, [], budget_left_minutes=5)
        b = adaptive.decide(COVERAGE, [], budget_left_minutes=5)
        self.assertEqual(a["decisions"], b["decisions"])

    def test_no_budget_means_stop(self):
        out = adaptive.decide(COVERAGE, [], budget_left_minutes=0.1, max_steps=2)
        self.assertEqual(out["decisions"][0]["action"], "stop")

    def test_policy_says_it_is_not_trained(self):
        out = adaptive.decide(COVERAGE, [], budget_left_minutes=5)
        self.assertFalse(out["policy"]["trained"])
        self.assertTrue(out["limitations"])

    def test_replay_reports_agreement_not_a_guess(self):
        steps = [{"page_url": "https://shop.test/"}, {"page_url": "https://shop.test/pricing"}]
        out = adaptive.replay(steps, COVERAGE)
        self.assertIn("agreement", out)
        self.assertEqual(out["pairs"], 1)


if __name__ == "__main__":
    unittest.main()
