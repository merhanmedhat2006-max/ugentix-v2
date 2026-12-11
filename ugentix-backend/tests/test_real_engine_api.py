"""Full chain: HTTP API -> backend -> runner -> RealEngine -> Chromium -> sample site -> report (needs Chromium installed)."""
import time
import unittest
from dataclasses import replace
from unittest import mock

from tests.test_engine import HAVE_BROWSER

try:
    from fastapi.testclient import TestClient
    from app.main import app
    import app.config as app_config, app.engine as app_engine, app.routers.tests as tests_router
except ImportError:  # pragma: no cover
    HAVE_BROWSER = False


@unittest.skipUnless(HAVE_BROWSER, "needs fastapi + Playwright Chromium")
class RealEngineThroughApi(unittest.TestCase):
    def test_full_flow(self):
        from tests import sample_site
        srv, url = sample_site.start()
        real = replace(app_config.settings, engine_mode="real", allow_private_targets=True)
        with mock.patch.object(app_engine, "settings", real), mock.patch.object(tests_router, "settings", real), TestClient(app) as c:
            tok = c.post("/api/auth/signup", json={"full_name": "E2E User", "email": "e2e-real@example.com", "password": "Secret123", "terms_accepted": True}).json()["access_token"]
            h = {"Authorization": f"Bearer {tok}"}
            application = c.post("/api/applications", headers=h, json={"application_name": "Sample", "target_url": url, "description": ""}).json()
            agents = [{"agent_id": f"a{i}", "agent_type": t, "agent_settings": {}, "enabled": True} for i, t in
                      enumerate(["ExplorerAgent", "GoalOrientedAgent", "FrustratedAgent", "AccessibilityAgent"])]
            r = c.post("/api/tests", headers=h, json={"application_id": application["application_id"], "test_configuration": {
                "target_url": url, "selected_agents": agents, "testing_goals": ["Locate the contact page", "Find the pricing page"],
                "simulation_settings": {"step_delay_ms": 0}}})
            self.assertEqual(r.status_code, 202, r.text)
            sim_id = r.json()["simulation_id"]
            end = time.time() + 90
            while time.time() < end:
                live = c.get(f"/api/simulations/{sim_id}/live", headers=h).json()
                if live["simulation_status"] in ("completed", "failed"):
                    break
                time.sleep(0.3)
            self.assertEqual(live["simulation_status"], "completed", live)
            det = c.get(f"/api/simulations/{sim_id}", headers=h).json()
            self.assertEqual(det["engine_mode"], "real")
            self.assertGreater(det["issue_count"], 5)
            self.assertEqual(set(det["agent_run_status"].values()), {"finished"})
            rep = c.get(f"/api/reports/report_{sim_id}", headers=h).json()
            self.assertTrue(any(i["issue_type"] == "broken_link" for i in rep["detected_issues"]))
            self.assertIn("health_score", rep["summary"])
            self.assertEqual(rep["recommendations"], [])  # Rule-based test has no grounded model recommendations
            self.assertTrue(all(not f["is_demo"] for f in rep["feedback_messages"]))
            issue = next((i for i in rep["detected_issues"] if i.get("code") == "inputs_unlabeled"), None)
            self.assertIsNotNone(issue, "sample site should produce the unlabeled-input finding")
            detail = c.get(f"/api/issues/{issue['issue_id']}", headers=h).json()
            self.assertTrue(detail["evidence"], "real run should attach evidence screenshot")
            evidence = detail["evidence"][0]
            self.assertTrue(evidence["url"])
            image = c.get(evidence["url"], headers=h)
            self.assertEqual(image.status_code, 200, image.text[:200])
            self.assertEqual(image.headers.get("content-type"), "image/png")
            self.assertGreater(len(image.content), 1000)
            # SSRF: private targets are refused when not explicitly allowed
            strict = replace(real, allow_private_targets=False)
            with mock.patch.object(tests_router, "settings", strict):
                bad = c.post("/api/tests", headers=h, json={"application_id": application["application_id"], "test_configuration": {
                    "target_url": "http://127.0.0.1:9", "selected_agents": agents[:1], "testing_goals": [], "simulation_settings": {}}})
                self.assertEqual((bad.status_code, bad.json()["error_code"]), (422, "validation_error"))
        srv.shutdown()


if __name__ == "__main__":
    unittest.main()
