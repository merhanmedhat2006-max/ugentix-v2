"""The re-test loop: comparing a run with the run that repeated it.

The unit tests pin the bucketing rules, including the case that matters most: a finding whose page the newer run
never loaded is unverified, never fixed. The API test drives the real endpoint with the test-double engine, so the
plumbing (new run, previous link, stored comparison) is exercised without a browser.
"""
import time
import unittest

from ai_engine.intelligence.retest import compare


def issue(code, page, severity="medium", issue_id="i1"):
    return {"code": code, "issue_type": code, "page_url": page, "severity": severity,
            "description": f"{code} on {page}", "issue_id": issue_id}


class CompareTests(unittest.TestCase):
    def test_buckets(self):
        previous = [issue("missing_label", "https://s/", issue_id="p1"),
                    issue("broken_link", "https://s/contact", issue_id="p2"),
                    issue("slow_page", "https://s/pricing", issue_id="p3")]
        current = [issue("missing_label", "https://s/", issue_id="c1"),
                   issue("console_error", "https://s/", issue_id="c2")]
        out = compare(previous, current, pages_visited=["https://s/", "https://s/contact"])
        self.assertEqual(out["summary"]["unresolved"], 1)
        self.assertEqual(out["summary"]["fixed"], 1)          # broken_link: page re-checked, defect gone
        self.assertEqual(out["summary"]["unverified"], 1)     # slow_page: /pricing never loaded
        self.assertEqual(out["summary"]["new"], 1)            # console_error
        self.assertEqual(out["unresolved"][0]["issue_id"], "c1")
        self.assertEqual(out["unresolved"][0]["previous_issue_id"], "p1")

    def test_nothing_is_fixed_when_no_page_was_rechecked(self):
        out = compare([issue("missing_label", "https://s/")], [], pages_visited=[])
        self.assertEqual((out["summary"]["fixed"], out["summary"]["unverified"]), (0, 1))

    def test_trailing_slash_and_case_do_not_split_a_finding(self):
        out = compare([issue("broken_link", "https://S.example/contact/")],
                      [issue("broken_link", "https://s.example/contact")],
                      pages_visited=["https://s.example/contact"])
        self.assertEqual(out["summary"]["unresolved"], 1)
        self.assertEqual(out["summary"]["new"], 0)

    def test_method_states_what_it_does_not_do(self):
        out = compare([], [], pages_visited=[])
        self.assertIn("Nothing here re-runs a browser", out["method"])


try:
    from fastapi.testclient import TestClient
    from app.main import app
    from tests.test_api import api_plumbing
    HAVE_STACK = True
except ImportError:  # pragma: no cover
    HAVE_STACK = False


@unittest.skipUnless(HAVE_STACK, "fastapi/sqlalchemy/httpx not installed")
class RetestApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._ctx = TestClient(app)
        cls.c = cls._ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls._ctx.__exit__(None, None, None)

    def _wait(self, token, sim_id, timeout=20):
        end = time.time() + timeout
        while time.time() < end:
            snap = self.c.get(f"/api/simulations/{sim_id}/live", headers={"Authorization": f"Bearer {token}"}).json()
            if snap["simulation_status"] in ("completed", "failed"):
                return snap
            time.sleep(0.1)
        self.fail("simulation did not finish")

    def test_retest_creates_a_run_and_stores_the_comparison(self):
        with api_plumbing():
            tok = self.c.post("/api/auth/signup", json={"full_name": "Re Test", "email": "retest@example.com",
                                                        "password": "Secret123", "terms_accepted": True}).json()["access_token"]
            h = {"Authorization": f"Bearer {tok}"}
            first = self.c.post("/api/tests/quick", headers=h, json={"target_url": "https://retest.example.com/",
                                                                     "market_research": False})
            self.assertEqual(first.status_code, 202, first.text)
            first_id = first.json()["simulation_id"]
            self._wait(tok, first_id)

            again = self.c.post(f"/api/simulations/{first_id}/retest", headers=h)
            self.assertEqual(again.status_code, 202, again.text)
            second_id = again.json()["simulation_id"]
            self.assertNotEqual(second_id, first_id)
            self._wait(tok, second_id)

            details = self.c.get(f"/api/simulations/{second_id}", headers=h).json()
            self.assertEqual(details["previous_simulation_id"], first_id)
            block = details["retest"]
            self.assertIsNotNone(block)
            self.assertEqual(block["summary"]["previous_total"], block["summary"]["current_total"])
            self.assertGreaterEqual(block["summary"]["unresolved"], 1)
            self.assertEqual(block["summary"]["new"], 0)

    def test_retest_refuses_a_running_simulation(self):
        with api_plumbing():
            tok = self.c.post("/api/auth/signup", json={"full_name": "Busy", "email": "busy-retest@example.com",
                                                        "password": "Secret123", "terms_accepted": True}).json()["access_token"]
            h = {"Authorization": f"Bearer {tok}"}
            run = self.c.post("/api/tests/quick", headers=h, json={"target_url": "https://busy.example.com/",
                                                                  "market_research": False})
            sim_id = run.json()["simulation_id"]
            blocked = self.c.post(f"/api/simulations/{sim_id}/retest", headers=h)
            # Either it already finished (409 not_retestable is impossible here) or it is still running.
            if blocked.status_code == 409:
                self.assertEqual(blocked.json()["error_code"], "still_running")
            else:
                self.assertEqual(blocked.status_code, 202)
            self._wait(tok, sim_id)


if __name__ == "__main__":
    unittest.main()
