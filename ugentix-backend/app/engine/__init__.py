"""Engine selection: there is one engine, and it drives a real browser.

The demo engine that used to fabricate a finished run is gone, and so is the HTTP fallback: nothing in the backend can
produce canned results or a weaker substitute for a browser run. When this machine cannot launch a browser the app
says what is missing and refuses to start, rather than reporting something it did not observe.
"""
from ai_engine.capabilities import BROWSER_REQUIRED_MESSAGE, browser_available

from ..config import settings

from .base import EventSink, SimulationEngine

try:  # the engine ships its own recommendation texts for each issue type
    from ai_engine.detector import RECOMMENDATIONS as _REAL
except ImportError:  # pragma: no cover
    _REAL = {}

RECOMMENDATIONS = dict(_REAL)


class BrowserRequired(RuntimeError):
    """Raised instead of starting a run this machine cannot make real."""


def get_engine() -> SimulationEngine:
    """The browser engine, or a refusal that says what is missing."""
    if settings.engine_mode != "real":
        raise RuntimeError(f"ENGINE_MODE={settings.engine_mode!r} is not available: this build has no demo or mock "
                           f"engine. Set ENGINE_MODE=real.")
    if not browser_available():
        raise BrowserRequired(BROWSER_REQUIRED_MESSAGE)
    from ai_engine import RealEngine

    return RealEngine(allow_private=settings.allow_private_targets)


__all__ = ["get_engine", "BrowserRequired", "EventSink", "SimulationEngine", "RECOMMENDATIONS"]
