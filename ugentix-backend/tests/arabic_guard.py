"""Arabic delivery guard: render every page in Arabic and fail on any English a reader would see.

Run directly (``python -m tests.arabic_guard``) or through ``tests/test_arabic_guard.py``. It starts the real
backend against a throwaway database with a seeded, finished report, then drives a real browser through the app in
Arabic. Every visible text node is checked: a run of Latin letters is a violation unless it is a URL, an id, a file
name, a model or library token, or an acronym. A value that cannot be translated must be shown as such a token or
left out, never as an English sentence.

Exit code 0 means clean. Exit code 1 means it found leaks; each one is printed with the route it appeared on.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
DIST = os.environ.get("UGENTIX_DIST", os.path.join(os.path.dirname(BACKEND), "ugentix-frontend", "dist"))

#: Tokens that may stay in Latin script: brands, library and model names, file extensions, protocols.
ALLOWED = {
    "ugentix", "gentix", "english", "arabic", "groq", "gemini", "tavily", "playwright", "networkx", "ortools", "hdbscan", "sklearn", "numpy",
    "sentence-transformers", "scikit-learn", "agglomerative", "tf-idf", "tfidf", "json", "csv", "pdf", "html", "css", "api", "url", "http", "https", "llm", "bge-m3",
    "all-minilm", "gpt-oss-120b", "gemini-2.5-flash", "tavily-search", "sqlite", "python", "windows", "linux",
    "macos", "jwt", "cp-sat", "pagerank", "bge", "minilm", "openai", "anthropic", "xai",
}
URL = re.compile(r"https?://\S+|www\.\S+")
IDENT = re.compile(r"\b(?:report|test|sim|app|issue|agent|notif|journey|action|step|fb|metric)_[0-9a-z]+\b")
FILE = re.compile(r"\b[\w-]+\.(?:json|csv|pdf|png|jpg|md|txt|zip|html|db)\b", re.I)
WORD = re.compile(r"[A-Za-z][A-Za-z0-9_'\u2019.:/@-]*")
SKIP_SELECTORS = ("script", "style", "code", "pre", "svg")
EMAIL = re.compile(r"^[\w.+-]+@[\w.-]+$")
VERSION = re.compile(r"^v?\d+(\.\d+)*$")
DOTTED = re.compile(r"^[\w-]+(\.[\w-]+)+$")
SNAKE_ID = re.compile(r"^[a-z]{2,12}(_[a-z0-9]+)+$")
SNAKE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+$")
HEX = re.compile(r"^[0-9a-f]{8,}$")
UNITS = {"ms", "kb", "mb", "gb", "px", "id", "ok"}


def _norm(token: str) -> str:
    return token.strip().strip(".,;:!?()[]\"\u2018\u2019\u201c\u201d'").lower()


def _allowed_token(token: str) -> bool:
    """A single Latin token a reader in Arabic would accept: a brand, an id, a code, an acronym, a number."""
    word = _norm(token)
    if not word:
        return True
    if word in ALLOWED or token.isupper() or len(word) <= 1:
        return True
    if EMAIL.match(word) or VERSION.match(word) or DOTTED.match(word):
        return True
    if SNAKE_ID.match(word) and any(ch.isdigit() for ch in word):
        return True
    if SNAKE.match(word) or HEX.match(word) or word in UNITS:
        return True
    if IDENT.fullmatch(word) or FILE.fullmatch(word):
        return True
    if URL.fullmatch(word):
        return True
    return False


def latin_runs(text: str) -> list[str]:
    """The Latin words in a text node that a reader in Arabic would read as English.

    Ids, URLs, file names, model and library names, acronyms and version numbers are kept together as one token
    and accepted; anything else is a leak, whether it is a single word or a sentence.
    """
    cleaned = URL.sub(" ", text)
    cleaned = IDENT.sub(" ", cleaned)
    cleaned = FILE.sub(" ", cleaned)
    out: list[str] = []
    for match in WORD.finditer(cleaned):
        token = match.group(0)
        if _allowed_token(token):
            continue
        out.append(token.strip(".,;:!?()[]'\u2018\u2019\u201c\u201d"))
    return [t for t in out if t]


def _seed(token: str, base: str) -> str:
    """Create one finished report so the data-heavy screens render with content instead of empty states."""
    import httpx

    client = httpx.Client(base_url=base, timeout=20)
    app_row = client.post("/api/applications", headers={"Authorization": f"Bearer {token}"},
                          json={"application_name": "متجر تجريبي", "target_url": "https://demo.example/"}).json()
    from app.database import SessionLocal
    from app.models import Issue, Simulation
    from app.security import create_access_token
    from app.models import User
    from datetime import datetime, timezone

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "guard@example.com").one()
        sim = Simulation(user_id=user.user_id, application_id=app_row["application_id"], test_id="test_guard0001",
                         simulation_status="completed", engine_mode="real",
                         test_configuration={"target_url": "https://demo.example/",
                                             "selected_agents": [{"agent_id": "agent_explorer", "agent_type": "ExplorerAgent",
                                                                  "agent_settings": {}, "enabled": True}],
                                             "testing_goals": ["الوصول إلى الإجراء الرئيسي"], "simulation_settings": {}},
                         agent_run_status={"agent_explorer": "finished"},
                         actions=[{"action_id": "action_1", "agent_id": "agent_explorer", "action_type": "goto",
                                   "page_url": "https://demo.example/", "timestamp": "2026-12-10T10:00:00Z",
                                   "action_result": "success"},
                                  {"action_id": "action_2", "agent_id": "agent_explorer", "action_type": "click",
                                   "page_url": "https://demo.example/contact", "timestamp": "2026-12-10T10:00:05Z",
                                   "action_result": "success"}],
                         journey_steps=[{"step_id": "step_1", "journey_id": "journey_1", "agent_id": "agent_explorer",
                                         "action": "Opened the site", "action_kind": "navigation",
                                         "page_url": "https://demo.example/",
                                         "timestamp": "2026-12-10T10:00:00Z", "status": "completed"},
                                        {"step_id": "step_2", "journey_id": "journey_1", "agent_id": "agent_explorer",
                                         "action": "Clicked the contact link", "action_kind": "click",
                                         "page_url": "https://demo.example/contact",
                                         "timestamp": "2026-12-10T10:00:05Z", "status": "completed"}],
                         performance_metrics=[{"metric_id": "metric_1", "metric_name": "page_load_time",
                                               "metric_value": 812.0, "unit": "ms",
                                               "timestamp": "2026-12-10T10:00:00Z"}],
                         agent_feedback=[],
                         issue_count=2, report_generated_at=datetime.now(timezone.utc),
                         ended_at=datetime.now(timezone.utc),
                         report_summary={
                             "health_score": 78, "issues_by_severity": {"high": 1, "medium": 1, "low": 0},
                             "finding_count": 2, "issue_rows": 2, "pages_visited": 2,
                             "pages": ["https://demo.example/", "https://demo.example/contact"],
                             "findings": [
                                 {"finding_id": "issue_1", "code": "missing_lang", "issue_type": "accessibility",
                                  "severity": "medium", "description": "The page does not declare its language.",
                                  "page_url": "https://demo.example/", "affected_pages": ["https://demo.example/"],
                                  "occurrences": 1, "params": {}, "related_agents": ["agent_explorer"]},
                                 {"finding_id": "issue_2", "code": "mixed_content", "issue_type": "broken_resource",
                                  "severity": "high", "description": "Insecure script blocked.",
                                  "page_url": "https://demo.example/contact",
                                  "affected_pages": ["https://demo.example/contact"], "occurrences": 2,
                                  "params": {"sample": "jquery.min.js"}, "related_agents": ["agent_explorer"]}],
                             "recommendations": [], "notes": [],
                             "llm": {"mode": "rule_based", "provider": "", "model": "", "reason": "guard fixture"}})
        db.add(sim)
        db.commit()
        for i, (code, sev, desc, page) in enumerate([
                ("missing_lang", "medium", "The page does not declare its language.", "https://demo.example/"),
                ("mixed_content", "high", "Insecure script blocked.", "https://demo.example/contact")], 1):
            db.add(Issue(user_id=user.user_id, application_id=app_row["application_id"],
                         simulation_id=sim.simulation_id, issue_type="accessibility" if i == 1 else "broken_resource",
                         description=desc, severity=sev, page_url=page, related_agent="agent_explorer",
                         related_agents=["agent_explorer"], code=code,
                         params={"sample": "jquery.min.js"} if code == "mixed_content" else {}))
        db.commit()
        return f"report_{sim.simulation_id}"
    finally:
        db.close()


def run() -> int:
    try:
        import uvicorn
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        print(f"guard cannot run: {exc}")
        return 2
    if not os.path.isdir(DIST):
        print(f"guard cannot run: no built frontend at {DIST}")
        return 2

    tmp = tempfile.mkdtemp(prefix="ugentix-guard-")
    os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(tmp, 'guard.db')}"
    os.environ["FRONTEND_DIST"] = DIST
    os.environ.setdefault("ALLOW_PRIVATE_TARGETS", "true")
    sys.path.insert(0, BACKEND)

    import uvicorn as _uvicorn
    from app.main import app as fastapi_app
    from app.database import init_db

    init_db()
    config = _uvicorn.Config(fastapi_app, host="127.0.0.1", port=0, log_level="warning")
    server = _uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 20
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        print("guard cannot run: the server did not start")
        return 2
    port = server.servers[0].sockets[0].getsockname()[1]
    base = f"http://127.0.0.1:{port}"

    import httpx
    client = httpx.Client(base_url=base, timeout=20)
    signup = client.post("/api/auth/signup", json={"full_name": "Guard User", "email": "guard@example.com",
                                                   "password": "Guard-check-2026", "terms_accepted": True})
    token = signup.json()["access_token"]
    report_id = _seed(token, base)

    # The market card needs search results the guard must not fetch: a recorded response stands in for them, so the
    # card is rendered (and checked) without a network search. Both branches are covered: with and without segments.
    fixtures = {}
    for name in ("intelligence_market", "intelligence_no_segment"):
        path = os.path.join(HERE, "_fixtures", f"{name}.json")
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                fixtures[name] = fh.read()
    served = {"body": fixtures.get("intelligence_market", "")}

    routes = ["/", "/dashboard", "/tests/new", "/applications", "/simulations", "/issues", "/reports",
              f"/reports/{report_id}", f"/evaluation?report={report_id}", "/evaluation", "/analytics",
              "/market", "/providers", "/notifications", "/settings", "/profile"]
    if fixtures:
        routes += [f"/reports/{report_id}?market=fixture"]

    violations: list[tuple[str, str, list[str]]] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 1000})
        page.add_init_script(f"window.__UGENTIX_API_URL__ = '{base}';")
        if fixtures:
            def _serve(route):
                route.fulfill(status=200, content_type="application/json", body=served["body"])
            page.route("**/api/reports/*/intelligence*", _serve)
        page.goto(base + "/", wait_until="domcontentloaded")
        page.evaluate("([t]) => { localStorage.setItem('ugentix_access_token', t); localStorage.setItem('ugentix_language', 'ar'); }",
                      [token])
        for route in routes:
            if route.endswith("?market=fixture"):
                served["body"] = fixtures.get("intelligence_no_segment", served["body"])
                route = route.split("?")[0]
            page.goto(base + route, wait_until="networkidle")
            page.wait_for_timeout(2500)
            texts = page.evaluate("""() => {
                const skip = ['SCRIPT','STYLE','CODE','PRE','SVG'];
                const out = [];
                const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
                while (walker.nextNode()) {
                    const node = walker.currentNode;
                    if (!node.nodeValue || !node.nodeValue.trim()) continue;
                    let el = node.parentElement, blocked = false;
                    while (el) {
                        if (skip.includes(el.tagName) || el.getAttribute('translate') === 'no') { blocked = true; break; }
                        el = el.parentElement;
                    }
                    if (!blocked) out.push(node.nodeValue.trim());
                }
                return out;
            }""")
            for text in texts:
                runs = latin_runs(text)
                if runs:
                    violations.append((route, " ".join(text.split()), runs))
        browser.close()
    server.should_exit = True
    thread.join(timeout=10)

    if not violations:
        print(f"arabic guard: clean across {len(routes)} routes")
        out = os.environ.get("UGENTIX_GUARD_REPORT")
        if out:
            import json
            with open(out, "w", encoding="utf-8") as fh:
                json.dump({"leaks": [], "tokens": {}}, fh)
            print(f"report written to {out}")
        return 0
    by_text: dict[str, set[str]] = {}
    tokens: dict[str, int] = {}
    for route, text, runs in violations:
        by_text.setdefault(text, set()).add(route)
        for run in runs:
            tokens[run] = tokens.get(run, 0) + 1
    print(f"arabic guard: {len(by_text)} leak(s) across {len(routes)} routes")
    for text in sorted(by_text, key=lambda t: (sorted(by_text[t])[0], t)):
        print(f"  {','.join(sorted(by_text[text]))}: {text!r}")
    out = os.environ.get("UGENTIX_GUARD_REPORT")
    if out:
        import json
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({"leaks": [{"text": t, "routes": sorted(by_text[t]), "tokens": latin_runs(t)}
                                 for t in sorted(by_text)],
                       "tokens": tokens}, fh, ensure_ascii=False, indent=1)
        print(f"report written to {out}")
    return 1


if __name__ == "__main__":
    sys.exit(run())
