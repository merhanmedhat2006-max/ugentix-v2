"""Framework-free tests: run with `python -m unittest` or pytest."""
import random
import unittest
from datetime import datetime

from app.security import (create_access_token, decode_access_token, hash_password, hash_reset_token,
                          new_reset_token, verify_password)
from app.services import stats


class SecurityTests(unittest.TestCase):
    def test_password_roundtrip(self):
        h = hash_password("Secret123")
        self.assertTrue(verify_password("Secret123", h))
        self.assertFalse(verify_password("secret123", h))
        self.assertNotIn("Secret123", h)

    def test_garbage_hash_is_rejected(self):
        self.assertFalse(verify_password("x", "not-a-hash"))

    def test_token_roundtrip_and_tamper(self):
        t = create_access_token("user_1")
        self.assertEqual(decode_access_token(t), "user_1")
        self.assertIsNone(decode_access_token(t + "x"))
        self.assertIsNone(decode_access_token("garbage"))

    def test_reset_tokens_are_hashed_and_unique(self):
        a, b = new_reset_token(), new_reset_token()
        self.assertNotEqual(a, b)
        self.assertNotEqual(hash_reset_token(a), a)


class StatsTests(unittest.TestCase):
    def test_empty_has_no_points(self):
        self.assertEqual(stats.weekly_points([], datetime(2026, 11, 28)), [])

    def test_weekly_points(self):
        now = datetime(2026, 11, 28, 12)  # Saturday; week starts Monday Nov 23
        pts = stats.weekly_points([datetime(2026, 11, 24), datetime(2026, 11, 27), datetime(2026, 11, 10)], now)
        self.assertEqual(len(pts), 6)
        self.assertEqual(pts[-1], {"label": "Nov 23", "value": 2})
        self.assertEqual(pts[-3], {"label": "Nov 9", "value": 1})

    def test_count_by_and_status(self):
        self.assertEqual(stats.count_by(["low", "high", "high", "weird"], stats.SEVERITIES), {"low": 1, "medium": 0, "high": 2})
        self.assertEqual(stats.application_status([]), "not_tested")
        self.assertEqual(stats.application_status(["completed"]), "tested")
        self.assertEqual(stats.application_status(["completed", "running"]), "testing")


if __name__ == "__main__":
    unittest.main()
