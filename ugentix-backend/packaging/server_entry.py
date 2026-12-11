"""Entry point for the portable Windows build (PyInstaller --onefile).

Runs the FastAPI app in-process and serves the built frontend.
The frontend folder is located robustly so the app works both through
ugentix.bat and when ugentix-server.exe is double-clicked directly.
Environment comes from ugentix.bat / the user's .env next to the exe.
"""
import os
import sys
from pathlib import Path


def _load_dotenv() -> None:
    env = Path(os.environ.get("UGENTIX_ENV_FILE", ".env"))
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


def _point_playwright_at_bundled_browser() -> None:
    """The shipped Chromium lives in ms-playwright next to the exe. Always use it (override any inherited value),
    otherwise the frozen Playwright driver looks inside its temp folder and fails with 'Executable doesn't exist'."""
    base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path.cwd()
    for cand in (base / "ms-playwright", Path.cwd() / "ms-playwright"):
        if cand.is_dir():
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(cand)
            return


_point_playwright_at_bundled_browser()

if "--selftest-browser" in sys.argv:  # used by the build to prove the bundled browser really launches
    from ai_engine.browser import BrowserSession
    with BrowserSession(allow_private=True) as b:
        b.page.goto("data:text/html,<title>ugentix-ok</title><h1>hi</h1>")
        title = b.page.title()
    print("SELFTEST_BROWSER_OK", title, flush=True)
    sys.exit(0 if title == "ugentix-ok" else 1)


def _find_frontend() -> "Path | None":
    candidates = []
    env_dir = os.environ.get("FRONTEND_DIST")
    if env_dir:
        candidates.append(Path(env_dir))
    if getattr(sys, "frozen", False):
        # PyInstaller onefile: __file__ is inside the temp extraction dir,
        # so use the exe's real location - the frontend folder sits next to it.
        candidates.append(Path(sys.executable).resolve().parent / "frontend")
    candidates.append(Path(__file__).resolve().parent / "frontend")
    candidates.append(Path.cwd() / "frontend")
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate
    return None


_frontend = _find_frontend()
if _frontend is not None:
    os.environ["FRONTEND_DIST"] = str(_frontend)
else:
    print("UGENTIX: frontend folder (with index.html) not found next to the app;", flush=True)
    print("the API will run but the web app will not be served.", flush=True)

import uvicorn  # noqa: E402

from app.main import app  # noqa: E402

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")
    except OSError as exc:
        print(f"UGENTIX could not start on port {port}: {exc}", flush=True)
        print("Another UGENTIX server (or another program) is already using this port.", flush=True)
        print("Close every ugentix-server window, then run ugentix.bat again.", flush=True)
        try:
            input("Press Enter to close this window...")
        except EOFError:
            pass
        sys.exit(1)
