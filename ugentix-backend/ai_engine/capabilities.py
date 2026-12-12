"""What this machine needs to run a test: a real browser, and the two commands that install it.

The product has one engine: the browser engine. This module answers whether that engine can run here. When it cannot,
the app says exactly what is missing and the commands that fix it, and refuses to start the run instead of producing
a weaker one.
"""
from __future__ import annotations

import os
from functools import lru_cache

#: The two commands that install the browser the engine drives.
INSTALL_COMMANDS = ("pip install playwright", "playwright install chromium")

#: Said on every screen that would otherwise offer a test this machine cannot run.
BROWSER_REQUIRED_MESSAGE = (
    "A test needs a real browser. Install it with two commands - pip install playwright, then "
    "playwright install chromium - and start the test again."
)
BROWSER_REQUIRED_MESSAGE_AR = (
    "الاختبار يحتاج متصفحاً حقيقياً. ثبّتيه بأمرين: pip install playwright ثم playwright install chromium، ثم ابدئي الاختبار من جديد."
)


def chromium_executable() -> str | None:
    return os.environ.get("UGENTIX_CHROMIUM_EXECUTABLE") or None


@lru_cache(maxsize=1)
def _playwright_state() -> tuple[bool, str]:
    """(installed, reason). Importing is not enough: the browser binary is a separate download."""
    try:
        import playwright  # noqa: F401
    except Exception as exc:  # ImportError, or a broken install (greenlet missing on free-threaded builds)
        return False, f"the playwright package is not importable ({exc.__class__.__name__})"
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            path = chromium_executable() or pw.chromium.executable_path
            if path and os.path.isfile(path):
                pw.chromium.launch(executable_path=chromium_executable(), headless=True).close()
    except Exception as exc:
        return False, f"playwright is installed but chromium is not available ({exc.__class__.__name__})"
    if not path or not os.path.exists(path):
        return False, "playwright is installed but the chromium browser was never downloaded"
    return True, ""


def browser_available() -> bool:
    """True only when the browser can actually launch here: a run is real or it does not happen."""
    return _playwright_state()[0]


def capability_report() -> dict:
    """The capability report the API and the screens use. Every field is something we actually checked."""
    ok, reason = _playwright_state()
    return {
        "browser": {
            "available": ok,
            "reason": reason,
            "reason_ar": ("المتصفح غير متاح: " + reason) if not ok else "",
            "install_commands": list(INSTALL_COMMANDS) if not ok else [],
            "message": "" if ok else BROWSER_REQUIRED_MESSAGE,
            "message_ar": "" if ok else BROWSER_REQUIRED_MESSAGE_AR,
        },
        # One engine, and it needs the browser: there is no degraded mode to fall back to.
        "can_run": ok,
        "engine": "browser" if ok else None,
    }


def reset_cache() -> None:
    """Forget the cached answer (tests change the environment under it)."""
    _playwright_state.cache_clear()
