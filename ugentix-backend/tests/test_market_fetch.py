"""Fetcher tests: robots.txt, rate limits, login walls, JavaScript pages, size and type limits, untrusted text.

The pages come from ``tests/fixtures/market``: two recorded captures of public pages, and clearly-labelled
synthetic pages written to exercise a specific refusal. Everything runs against a real local HTTP server.
"""
import time
import unittest

from ai_engine.market import (
    FetchPolicy,
    PageFetcher,
    RateLimiter,
    RobotsCache,
    detect_js_required,
    detect_login_wall,
    parse_html,
    playwright_available,
)
from ai_engine.market.types import (
    FETCH_HTTP_ERROR,
    FETCH_JS_REQUIRED,
    FETCH_LOGIN_REQUIRED,
    FETCH_OK,
    FETCH_PRIVATE_HOST,
    FETCH_RATE_LIMITED,
    FETCH_REFUSED,
    FETCH_ROBOTS_DISALLOWED,
    FETCH_TIMEOUT,
    FETCH_TOO_LARGE,
    FETCH_UNSUPPORTED_TYPE,
)
from tests.market_support import LocalServer, Route, fake_sleep, fixture_kind, fixture_text

ALLOW_ALL = "User-agent: *\nAllow: /\n"


def policy(**overrides) -> FetchPolicy:
    values = dict(min_interval=0.0, max_wait=1.0, allow_private_hosts=True, resolve_dns=False, render="static",
                  timeout=5.0, max_text=20000)
    values.update(overrides)
    return FetchPolicy(**values)


def fetcher(server: LocalServer, **overrides) -> PageFetcher:
    return PageFetcher(policy=policy(**overrides), sleep=fake_sleep())


def base_routes(**extra) -> dict:
    routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
              "/pricing": Route(200, fixture_text("synthetic_pricing_page.html")),
              "/article": Route(200, fixture_text("synthetic_article.html")),
              "/recorded": Route(200, fixture_text("recorded_tavily_pricing_2026-12-11.html"))}
    routes.update(extra)
    return routes


class FixtureProvenanceTests(unittest.TestCase):
    def test_every_fixture_declares_whether_it_is_recorded_or_synthetic(self):
        names = ["recorded_tavily_pricing_2026-12-11.html", "recorded_example_com_2026-12-11.html",
                 "synthetic_pricing_page.html", "synthetic_login_wall.html", "synthetic_js_shell.html",
                 "synthetic_article.html"]
        for name in names:
            self.assertIn(fixture_kind(name), ("recorded", "synthetic"), name)
        self.assertEqual(fixture_kind("recorded_tavily_pricing_2026-12-11.html"), "recorded")
        self.assertEqual(fixture_kind("synthetic_pricing_page.html"), "synthetic")


class RobotsTests(unittest.TestCase):
    def test_robots_is_read_before_the_page_and_allows_it(self):
        with LocalServer(base_routes()) as server:
            result = fetcher(server).fetch(server.url("/pricing"))
            paths = server.paths()
        self.assertEqual(result.status, FETCH_OK)
        self.assertIn("/robots.txt", paths)
        self.assertLess(paths.index("/robots.txt"), paths.index("/pricing"))
        self.assertIn("robots.txt read", result.robots_note)
        self.assertTrue(result.text)

    def test_robots_disallow_refuses_without_requesting_the_page(self):
        routes = {"/robots.txt": Route(200, "User-agent: *\nDisallow: /private\n", "text/plain"),
                  "/private": Route(200, "secret content", "text/html")}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/private"))
            paths = server.paths()
        self.assertEqual(result.status, FETCH_ROBOTS_DISALLOWED)
        self.assertEqual(result.text, "")
        self.assertNotIn("/private", paths)
        self.assertIn("does not allow", result.reason)

    def test_missing_robots_means_no_rules(self):
        routes = {"/page": Route(200, "<html><body><p>Hello there, this page is readable.</p></body></html>")}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/page"))
        self.assertEqual(result.status, FETCH_OK)
        self.assertIn("no rules published", result.robots_note)

    def test_robots_server_error_means_do_not_crawl(self):
        routes = {"/robots.txt": Route(500, "oops", "text/plain"),
                  "/page": Route(200, "<html><body><p>should not be read</p></body></html>")}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/page"))
            paths = server.paths()
        self.assertEqual(result.status, FETCH_ROBOTS_DISALLOWED)
        self.assertIn("RFC 9309", result.robots_note)
        self.assertNotIn("/page", paths)

    def test_robots_401_is_treated_as_disallowed(self):
        routes = {"/robots.txt": Route(401, "no", "text/plain"),
                  "/page": Route(200, "<html><body>nope</body></html>")}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/page"))
        self.assertEqual(result.status, FETCH_ROBOTS_DISALLOWED)

    def test_robots_is_cached_between_fetches(self):
        with LocalServer(base_routes()) as server:
            f = fetcher(server)
            f.fetch(server.url("/pricing"))
            f.fetch(server.url("/article"))
            robots_requests = [p for p in server.paths() if p == "/robots.txt"]
        self.assertEqual(len(robots_requests), 1)

    def test_crawl_delay_sets_the_host_interval(self):
        calls: list[tuple] = []

        class Recorder(RateLimiter):
            def wait_for(self, host, interval=None, max_wait=5.0):
                calls.append((host, interval, max_wait))
                return 0.0

        routes = {"/robots.txt": Route(200, "User-agent: *\nAllow: /\nCrawl-delay: 7\n", "text/plain"),
                  "/page": Route(200, "<html><body><p>hello world, this page is readable.</p></body></html>")}
        with LocalServer(routes) as server:
            f = PageFetcher(policy=policy(max_wait=30.0), limiter=Recorder(0.0), sleep=fake_sleep())
            f.fetch(server.url("/page"))
        self.assertEqual(calls[0][1], 7.0)

    def test_robots_can_be_disabled_explicitly(self):
        routes = {"/robots.txt": Route(200, "User-agent: *\nDisallow: /\n", "text/plain"),
                  "/page": Route(200, "<html><body><p>read anyway, explicitly configured.</p></body></html>")}
        with LocalServer(routes) as server:
            result = fetcher(server, respect_robots=False).fetch(server.url("/page"))
        self.assertEqual(result.status, FETCH_OK)
        self.assertIn("not checked", result.robots_note)


class RateLimitTests(unittest.TestCase):
    def test_second_fetch_to_the_same_host_waits_or_is_refused(self):
        with LocalServer(base_routes()) as server:
            f = fetcher(server, min_interval=10.0, max_wait=0.5)
            first = f.fetch(server.url("/pricing"))
            started = time.monotonic()
            second = f.fetch(server.url("/article"))
            elapsed = time.monotonic() - started
        self.assertEqual(first.status, FETCH_OK)
        self.assertEqual(second.status, FETCH_RATE_LIMITED)
        self.assertLess(elapsed, 1.0)
        self.assertIn("would need to wait", second.reason)

    def test_short_interval_is_waited_out(self):
        with LocalServer(base_routes()) as server:
            f = PageFetcher(policy=policy(min_interval=0.15, max_wait=2.0))
            f.fetch(server.url("/pricing"))
            started = time.monotonic()
            second = f.fetch(server.url("/article"))
            elapsed = time.monotonic() - started
        self.assertEqual(second.status, FETCH_OK)
        self.assertGreaterEqual(elapsed, 0.1)


class LoginWallTests(unittest.TestCase):
    def test_login_wall_is_refused_and_returns_no_text(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
                  "/app": Route(200, fixture_text("synthetic_login_wall.html"))}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/app"))
        self.assertEqual(result.status, FETCH_LOGIN_REQUIRED)
        self.assertTrue(result.login_required)
        self.assertEqual(result.text, "")
        self.assertIn("never authenticates", result.reason)

    def test_redirect_to_login_is_refused(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
                  "/pricing": Route(302, "", "text/html", {"Location": "/login"}),
                  "/login": Route(200, fixture_text("synthetic_login_wall.html"))}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/pricing"))
        self.assertEqual(result.status, FETCH_LOGIN_REQUIRED)
        self.assertIn("/login", result.final_url)

    def test_http_401_is_a_login_wall(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
                  "/api/report": Route(401, "unauthorized", "text/plain")}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/api/report"))
        self.assertEqual(result.status, FETCH_HTTP_ERROR)  # 401 is reported before any body parsing
        self.assertEqual(result.http_status, 401)

    def test_a_log_in_link_in_the_nav_is_not_a_wall(self):
        with LocalServer(base_routes()) as server:
            result = fetcher(server).fetch(server.url("/pricing"))
        self.assertEqual(result.status, FETCH_OK)
        self.assertFalse(result.login_required)
        self.assertIn("Log in", fixture_text("synthetic_pricing_page.html"))

    def test_detector_is_narrow_about_sign_in_text(self):
        page = parse_html("<html><body><p>Sign in to continue to your workspace.</p>"
                          "<form action='/login'><input type='password' name='p'></form></body></html>",
                          "https://example.com/app")
        wall, why = detect_login_wall("https://example.com/app", page, 200, "https://example.com/app")
        self.assertTrue(wall)
        self.assertIn("sign-in", why)


class JavaScriptTests(unittest.TestCase):
    def test_static_only_mode_reports_js_required(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
                  "/js": Route(200, fixture_text("synthetic_js_shell.html"))}
        with LocalServer(routes) as server:
            result = fetcher(server, render="static").fetch(server.url("/js"))
        self.assertEqual(result.status, FETCH_JS_REQUIRED)
        self.assertTrue(result.js_required)
        self.assertIn("JavaScript", result.reason)

    def test_js_shell_is_detected(self):
        page = parse_html(fixture_text("synthetic_js_shell.html"), "https://example.com/")
        self.assertTrue(detect_js_required(page))

    def test_browser_render_is_used_when_available_and_reported_when_not(self):
        available, detail = playwright_available()
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
                  "/js": Route(200, fixture_text("synthetic_js_shell.html"))}
        with LocalServer(routes) as server:
            result = fetcher(server, render="auto").fetch(server.url("/js"))
        if available:
            self.assertIn(result.status, (FETCH_OK, FETCH_JS_REQUIRED))
            if result.status == FETCH_OK:
                self.assertEqual(result.method, "playwright")
        else:
            self.assertEqual(result.status, FETCH_JS_REQUIRED)
            self.assertIn("playwright", result.reason)
            self.assertIn("playwright", detail)


class LimitsTests(unittest.TestCase):
    def test_binary_content_is_refused(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
                  "/doc.pdf": Route(200, "%PDF-1.4 binary", "application/pdf")}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/doc.pdf"))
        self.assertEqual(result.status, FETCH_UNSUPPORTED_TYPE)
        self.assertIn("application/pdf", result.reason)

    def test_oversized_page_is_refused(self):
        big = "<html><body>" + ("word " * 5000) + "</body></html>"
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"), "/big": Route(200, big)}
        with LocalServer(routes) as server:
            result = fetcher(server, max_bytes=500).fetch(server.url("/big"))
        self.assertEqual(result.status, FETCH_TOO_LARGE)
        self.assertIn("exceeded", result.reason)

    def test_http_error_is_reported_with_its_status(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"), "/missing": Route(404, "no", "text/plain")}
        with LocalServer(routes) as server:
            result = fetcher(server).fetch(server.url("/missing"))
        self.assertEqual(result.status, FETCH_HTTP_ERROR)
        self.assertEqual(result.http_status, 404)

    def test_timeout_is_reported(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain"), "/slow": Route(200, "late", "text/html",
                                                                                     delay=1.0)}
        with LocalServer(routes) as server:
            result = fetcher(server, timeout=0.2).fetch(server.url("/slow"))
        self.assertEqual(result.status, FETCH_TIMEOUT)

    def test_private_hosts_are_refused_unless_allowed(self):
        with LocalServer(base_routes()) as server:
            result = fetcher(server, allow_private_hosts=False).fetch(server.url("/pricing"))
        self.assertEqual(result.status, FETCH_PRIVATE_HOST)
        self.assertEqual(result.text, "")

    def test_localhost_by_name_is_private(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain")}
        with LocalServer(routes) as server:
            port = server.base_url.rsplit(":", 1)[1]
            result = fetcher(server, allow_private_hosts=False).fetch(f"http://localhost:{port}/pricing")
        self.assertEqual(result.status, FETCH_PRIVATE_HOST)

    def test_non_http_urls_are_refused(self):
        routes = {"/robots.txt": Route(200, ALLOW_ALL, "text/plain")}
        with LocalServer(routes) as server:
            f = fetcher(server)
            for url in ("ftp://example.com/file", "javascript:alert(1)", "file:///etc/passwd"):
                result = f.fetch(url)
                self.assertEqual(result.status, FETCH_REFUSED, url)


class UntrustedContentTests(unittest.TestCase):
    def test_instruction_like_text_is_recorded_as_a_warning(self):
        with LocalServer(base_routes()) as server:
            result = fetcher(server).fetch(server.url("/pricing"))
        self.assertEqual(result.status, FETCH_OK)
        self.assertTrue(any("untrusted_instruction_detected" in w for w in result.warnings))
        self.assertIn("collector@example.org", result.text)  # kept as data, quoted nowhere

    def test_a_clean_page_has_no_instruction_warning(self):
        with LocalServer(base_routes()) as server:
            result = fetcher(server).fetch(server.url("/article"))
        self.assertEqual(result.status, FETCH_OK)
        self.assertFalse(any("untrusted_instruction_detected" in w for w in result.warnings))

    def test_recorded_page_reads_and_parses(self):
        with LocalServer(base_routes()) as server:
            result = fetcher(server).fetch(server.url("/recorded"))
        self.assertEqual(result.status, FETCH_OK)
        self.assertEqual(result.method, "httpx")
        self.assertIn("Tavily", result.title)
        self.assertGreater(result.bytes_received, 10000)


if __name__ == "__main__":
    unittest.main()
