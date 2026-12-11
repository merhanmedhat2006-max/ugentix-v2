"""Test helpers for the market client: fixture loading and a real local HTTP server.

The server is a real socket on 127.0.0.1, so provider and fetcher tests exercise the actual HTTP path -
request construction, status handling, headers, streaming and decoding - instead of a mocked transport.
Every fixture says in its own file whether it was recorded from the live web or written by hand.
"""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "market"


def fixture_path(name: str) -> Path:
    path = FIXTURES / name
    if not path.exists():
        raise FileNotFoundError(f"missing fixture {name!r} in {FIXTURES}")
    return path


def fixture_text(name: str) -> str:
    return fixture_path(name).read_text(encoding="utf-8")


def fixture_envelope(name: str) -> dict:
    """A provider fixture: {'fixture': {...provenance...}, 'status': int, 'body': {...}}."""
    return json.loads(fixture_text(name))


def fixture_kind(name: str) -> str:
    """``recorded`` (captured from the live web) or ``synthetic`` (written by hand, labelled as such)."""
    path = fixture_path(name)
    if path.suffix == ".json":
        return fixture_envelope(name)["fixture"]["kind"]
    head = path.read_text(encoding="utf-8", errors="replace")[:400]
    if "FIXTURE: recorded" in head:
        return "recorded"
    if "FIXTURE: synthetic" in head:
        return "synthetic"
    return "unknown"


@dataclass
class Route:
    status: int = 200
    body: str = ""
    content_type: str = "text/html; charset=utf-8"
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0.0


@dataclass
class RecordedRequest:
    method: str
    path: str
    headers: dict[str, str]
    body: str


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _serve(self, method: str) -> None:
        server = self.server  # type: ignore[assignment]
        length = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(length).decode("utf-8", "replace") if length else ""
        server.requests.append(RecordedRequest(method, self.path,
                                               {k.lower(): v for k, v in self.headers.items()}, raw))  # type: ignore[attr-defined]
        path = self.path.split("?")[0]
        route = server.routes.get(path) or server.routes.get("*")  # type: ignore[attr-defined]
        if isinstance(route, list):  # a queue of responses, for retry/backoff tests
            route = route.pop(0) if len(route) > 1 else route[0]
        if route is None:
            route = Route(404, "not found", "text/plain")
        if route.delay:
            import time

            time.sleep(route.delay)
        body = route.body.encode("utf-8")
        self.send_response(route.status)
        self.send_header("Content-Type", route.content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in route.headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        self._serve("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._serve("POST")

    def log_message(self, *args) -> None:  # silence the test output
        return


class LocalServer:
    def __init__(self, routes: dict[str, Route]):
        self.routes = routes
        self.requests: list[RecordedRequest] = []
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._httpd.routes = routes  # type: ignore[attr-defined]
        self._httpd.requests = self.requests  # type: ignore[attr-defined]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def __enter__(self) -> "LocalServer":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)

    @property
    def base_url(self) -> str:
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}"

    def url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def paths(self) -> list[str]:
        return [r.path for r in self.requests]

    def requests_to(self, path: str) -> list[RecordedRequest]:
        return [r for r in self.requests if r.path.split("?")[0] == path]


@contextmanager
def provider_server(body_fixture: str | None = None, status: int | None = None, path: str = "/search"):
    """Serve one provider response (from a labelled fixture) plus a permissive robots.txt."""
    if body_fixture:
        envelope = fixture_envelope(body_fixture)
        status = envelope["status"] if status is None else status
        body = json.dumps(envelope["body"])
        content_type = envelope.get("content_type", "application/json")
    else:
        body, status, content_type = "{}", status or 200, "application/json"
    routes = {path: Route(status, body, content_type),
              "/robots.txt": Route(200, "User-agent: *\nAllow: /\n", "text/plain")}
    with LocalServer(routes) as server:
        yield server


def fake_sleep(recorded: list[float] | None = None):
    def _sleep(seconds: float) -> None:
        if recorded is not None:
            recorded.append(seconds)
    return _sleep
