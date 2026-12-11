"""Single-account deployments: the account is created from the environment and open signup is closed."""
import unittest
from dataclasses import replace
from unittest import mock

try:
    from fastapi.testclient import TestClient
    from app.main import app
    import app.config as app_config
    import app.routers.auth as auth_router
    from app.database import SessionLocal
    from app.services.bootstrap import ensure_admin
    HAVE_APP = True
except ImportError:  # pragma: no cover
    HAVE_APP = False

EMAIL = "owner@ugentix.test"
PASSWORD = "Deploy-check-2026"


@unittest.skipUnless(HAVE_APP, "needs fastapi")
class SingleAccountTests(unittest.TestCase):
    def _settings(self, **over):
        base = replace(app_config.settings, admin_email=EMAIL, admin_password=PASSWORD, admin_name="Owner")
        return replace(base, **over)

    def test_the_account_is_created_once_and_can_sign_in(self):
        with mock.patch.object(app_config, "settings", self._settings()):
            db = SessionLocal()
            try:
                self.assertEqual(ensure_admin(db), EMAIL)
                self.assertEqual(ensure_admin(db), EMAIL)  # idempotent: a restart does not duplicate it
            finally:
                db.close()
            with TestClient(app) as c:
                r = c.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
                self.assertEqual(r.status_code, 200, r.text)
                self.assertIn("access_token", r.json())

    def test_open_signup_is_closed(self):
        with mock.patch.object(app_config, "settings", self._settings()), \
                mock.patch.object(auth_router, "settings", self._settings()):
            with TestClient(app) as c:
                r = c.post("/api/auth/signup", json={"full_name": "Someone Else", "email": "stranger@example.com",
                                                    "password": "Secret123", "terms_accepted": True})
                self.assertEqual(r.status_code, 403, r.text)
                self.assertEqual(r.json()["error_code"], "signup_disabled")

    def test_a_short_password_is_refused_and_creates_nothing(self):
        with mock.patch.object(app_config, "settings", self._settings(admin_password="short")):
            db = SessionLocal()
            try:
                self.assertIsNone(ensure_admin(db))
            finally:
                db.close()

    def test_no_credentials_means_no_single_account_mode(self):
        with mock.patch.object(app_config, "settings", replace(app_config.settings, admin_email="", admin_password="")):
            db = SessionLocal()
            try:
                self.assertIsNone(ensure_admin(db))
            finally:
                db.close()
