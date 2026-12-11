"""No browser, no run: the app refuses instead of producing a weaker report, and says how to fix it."""
import unittest
from unittest import mock

from tests.test_engine import HAVE_BROWSER

try:
    from fastapi.testclient import TestClient
    from app.main import app
    import ai_engine.capabilities as capabilities
except ImportError:  # pragma: no cover
    HAVE_BROWSER = False


@unittest.skipUnless(HAVE_BROWSER, "needs fastapi")
class BrowserRequiredTests(unittest.TestCase):
    def test_capability_report_without_a_browser_offers_the_commands(self):
        with mock.patch.object(capabilities, "_playwright_state", return_value=(False, "chromium is not installed")):
            capabilities.reset_cache()
            report = capabilities.capability_report()
        capabilities.reset_cache()
        self.assertFalse(report["can_run"])
        self.assertIsNone(report["engine"])
        self.assertFalse(report["browser"]["available"])
        self.assertEqual(report["browser"]["install_commands"], ["pip install playwright", "playwright install chromium"])
        self.assertIn("playwright install chromium", report["browser"]["message"])
        self.assertNotIn("http", str(report).lower())

    def test_start_is_refused_and_no_simulation_is_created(self):
        with mock.patch.object(capabilities, "_playwright_state", return_value=(False, "chromium is not installed")):
            capabilities.reset_cache()
            with TestClient(app) as c:
                tok = c.post("/api/auth/signup", json={"full_name": "No Browser", "email": "nobrowser@example.com",
                                                      "password": "Secret123", "terms_accepted": True}).json()["access_token"]
                h = {"Authorization": f"Bearer {tok}"}
                r = c.post("/api/tests/quick", headers=h, json={"application_name": "Site", "target_url": "https://example.com/"})
                self.assertEqual(r.status_code, 409, r.text)
                body = r.json()
                self.assertEqual(body["error_code"], "browser_missing")
                self.assertEqual(body["details"]["install_commands"],
                                 ["pip install playwright", "playwright install chromium"])
                self.assertEqual(c.get("/api/simulations", headers=h).json(), [])
        capabilities.reset_cache()
