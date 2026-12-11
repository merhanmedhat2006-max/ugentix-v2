"""Test-only doubles. Nothing here is importable from the application: no module under app/ or ai_engine/ imports
this package, no environment variable or configuration value can select it, and the shipped package contains no
mock provider to fall back to. Tests wire these in explicitly with monkeypatch."""
