"""CORS stays tight in deployments while supporting arbitrary local development ports."""
import os
import unittest
from unittest.mock import patch

from app.config import Settings
from fastapi.testclient import TestClient
from app.main import app


class CorsTests(unittest.TestCase):
    def test_local_origins_on_any_port_are_allowed_by_default(self):
        with TestClient(app) as client:
            for origin in ("http://localhost:8765", "http://127.0.0.1:43210"):
                response = client.options(
                    "/api/auth/login",
                    headers={"Origin": origin, "Access-Control-Request-Method": "POST",
                             "Access-Control-Request-Headers": "content-type"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers.get("access-control-allow-origin"), origin)

    def test_unrelated_origins_are_not_allowed_by_default(self):
        with TestClient(app) as client:
            response = client.options(
                "/api/auth/login",
                headers={"Origin": "http://attacker.example:8765",
                         "Access-Control-Request-Method": "POST"},
            )
            self.assertNotIn("access-control-allow-origin", response.headers)

    def test_explicit_deployment_allowlist_disables_local_origin_regex(self):
        with patch.dict(os.environ, {"CORS_ORIGINS": "https://app.example.com"}):
            configured = Settings()
        self.assertEqual(configured.cors_origins, ("https://app.example.com",))
        self.assertIsNone(configured.cors_origin_regex)
