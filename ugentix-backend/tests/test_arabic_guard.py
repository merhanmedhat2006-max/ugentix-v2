"""The Arabic delivery guard, as a test: every page is rendered in Arabic and must show no English.

Skipped when the browser or the built frontend is missing, so a plain `pytest` run on a machine without them still
passes. Run it directly with `python -m tests.arabic_guard` to see each leak with its route.
"""
import importlib.util
import os

import pytest

from tests import arabic_guard

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.environ.get("UGENTIX_DIST", os.path.join(os.path.dirname(os.path.dirname(HERE)), "ugentix-frontend", "dist"))


@pytest.mark.skipif(importlib.util.find_spec("playwright") is None, reason="playwright is not installed")
@pytest.mark.skipif(not os.path.isdir(DIST), reason="the frontend is not built (run npm run build)")
def test_no_english_leaks_in_the_arabic_interface(capsys):
    assert arabic_guard.run() == 0, capsys.readouterr().out
