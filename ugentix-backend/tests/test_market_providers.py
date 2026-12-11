"""Provider adapter tests: request contracts, recorded responses, failure mapping, fallback, no key leakage.

Every request goes over a real socket to a local HTTP server that serves the fixtures in
``tests/fixtures/market``. Success payloads are labelled ``synthetic`` (no API key was available to capture a
real search); the 401/422/403 bodies are labelled ``recorded`` because they are verbatim captures from the live
provider endpoints. No live provider API is called by these tests.
"""
import json
import unittest

from ai_engine.market import (
    SEARCH_UNAVAILABLE,
    BraveProvider,
    ProviderError,
    SearchResponse,
    SearchResult,
    SearchRouter,
    SearchUnavailable,
    SerperProvider,
    TavilyProvider,
    build_provider,
    build_providers,
    provider_order,
)
from tests.market_support import (
    LocalServer,
    Route,
    fake_sleep,
    fixture_envelope,
    fixture_kind,
    provider_server,
)

KEY = "tvly-TESTKEY-do-not-log-this-1234567890"


def tavily(server: LocalServer, key: str = KEY, **kwargs) -> TavilyProvider:
    kwargs.setdefault("sleep", fake_sleep())
    kwargs.setdefault("min_interval", 0)
    kwargs.setdefault("retries", 0)
    return TavilyProvider(api_key=key, base_url=server.base_url, **kwargs)


def brave(server: LocalServer, key: str = "brave-TESTKEY-000", **kwargs) -> BraveProvider:
    kwargs.setdefault("sleep", fake_sleep())
    kwargs.setdefault("min_interval", 0)
    kwargs.setdefault("retries", 0)
    return BraveProvider(api_key=key, base_url=server.base_url, **kwargs)


def serper(server: LocalServer, key: str = "serper-TESTKEY-000", **kwargs) -> SerperProvider:
    kwargs.setdefault("sleep", fake_sleep())
    kwargs.setdefault("min_interval", 0)
    kwargs.setdefault("retries", 0)
    return SerperProvider(api_key=key, base_url=server.base_url, **kwargs)


class NoKeyTests(unittest.TestCase):
    def test_no_key_means_search_unavailable_not_an_error(self):
        router = SearchRouter.from_env({})
        self.assertEqual(router.configured, [])
        response = router.search("zephyr analytics pricing")
        self.assertEqual(response.status, SEARCH_UNAVAILABLE)
        self.assertEqual(response.results, [])
        self.assertIn("TAVILY_API_KEY", response.note)
        self.assertIn("supply the source URLs", response.note)

    def test_unconfigured_provider_refuses_to_search(self):
        with self.assertRaises(SearchUnavailable):
            TavilyProvider(env={}).search("anything")

    def test_status_lines_say_what_is_missing(self):
        router = SearchRouter.from_env({})
        lines = router.capability_lines()
        # Gemini grounding is the primary source, then the three independent search APIs
        self.assertEqual(len(lines), 4)
        self.assertTrue(all(line.startswith("MISS") for line in lines))
        self.assertTrue(any("GEMINI_API_KEY" in line for line in lines))
        self.assertTrue(any("TAVILY_API_KEY" in line for line in lines))
        self.assertTrue(any("BRAVE_API_KEY" in line for line in lines))
        self.assertTrue(any("SERPER_API_KEY" in line for line in lines))

    def test_key_presence_is_reported_without_the_value(self):
        provider = TavilyProvider(env={"TAVILY_API_KEY": KEY})
        status = provider.status()
        self.assertTrue(status.configured)
        self.assertEqual(status.key_present_in, "TAVILY_API_KEY")
        self.assertNotIn(KEY, json.dumps(status.as_dict()))
        self.assertNotIn(KEY, status.line())

    def test_brave_accepts_either_env_name(self):
        for name in ("BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY"):
            provider = BraveProvider(env={name: "k"})
            self.assertTrue(provider.configured, name)
            self.assertEqual(provider.status().key_present_in, name)

    def test_provider_order_can_be_overridden_and_unknown_names_are_dropped(self):
        self.assertEqual(provider_order({"UGENTIX_SEARCH_PROVIDERS": "serper, tavily, bing"}),
                         ["serper", "tavily"])
        self.assertEqual(provider_order({}), ["gemini", "tavily", "brave", "serper"])
        self.assertEqual([p.name for p in build_providers({})], ["gemini", "tavily", "brave", "serper"])

    def test_gemini_grounding_is_primary_and_groq_is_never_a_search_provider(self):
        # Groq has no built-in web search, so it must not appear in this path at all.
        self.assertEqual(provider_order({})[0], "gemini")
        self.assertNotIn("groq", provider_order({}))
        provider = build_provider("gemini", env={"GEMINI_API_KEY": KEY, "GEMINI_MODEL": "gemini-2.5-flash"})
        self.assertTrue(provider.configured)
        self.assertEqual(provider.model, "gemini-2.5-flash")
        self.assertIn("grounding", provider.status().note)
        self.assertNotIn(KEY, json.dumps(provider.status().as_dict()))

    def test_gemini_grounding_maps_citations_to_results_and_never_invents_one(self):
        from ai_engine.llm.providers import ModelResponse, Usage

        provider = build_provider("gemini", env={"GEMINI_API_KEY": KEY})

        def fake_search(query, max_results=5):
            return [{"title": "Market size", "url": "https://example.org/report",
                     "snippet": "the market grew", "retrieved_at": "2026-12-11T00:00:00+00:00"},
                    {"title": "duplicate", "url": "https://example.org/report", "snippet": "same url"},
                    {"title": "broken", "url": "", "snippet": "no url"}]

        provider._llm_provider = lambda: type("P", (), {"search": staticmethod(fake_search)})()
        response = provider.search("market size", max_results=5)
        self.assertEqual([r.url for r in response.results], ["https://example.org/report"])
        self.assertEqual(response.results[0].provider, "gemini")
        self.assertEqual(response.results[0].retrieved_at, "2026-12-11T00:00:00+00:00")
        self.assertEqual(response.status, "ok")

    def test_a_grounding_failure_is_reported_as_a_provider_failure(self):
        from ai_engine.llm.errors import ProviderError as LLMProviderError

        provider = build_provider("gemini", env={"GEMINI_API_KEY": KEY})

        def failing(query, max_results=5):
            raise LLMProviderError("gemini", "rate_limit", "429 too many requests", http_status=429,
                                   retry_after_s=30.0)

        provider._llm_provider = lambda: type("P", (), {"search": staticmethod(failing)})()
        with self.assertRaises(ProviderError) as caught:
            provider.search("market size")
        self.assertEqual(caught.exception.code, "rate_limit")
        self.assertEqual(caught.exception.http_status, 429)
        self.assertEqual(caught.exception.retry_after, 30.0)

    def test_the_router_falls_to_an_independent_api_when_grounding_fails(self):
        from ai_engine.llm.errors import ProviderError as LLMProviderError

        gemini = build_provider("gemini", env={"GEMINI_API_KEY": KEY})
        gemini._llm_provider = lambda: type("P", (), {"search": staticmethod(
            lambda q, max_results=5: (_ for _ in ()).throw(
                LLMProviderError("gemini", "quota_exhausted", "quota exhausted", http_status=429)))})()
        tavily = build_provider("tavily", env={"TAVILY_API_KEY": KEY})
        tavily.search = lambda query, max_results=5: SearchResponse(
            query=query, status="ok", provider="tavily",
            results=[SearchResult(title="T", url="https://tavily.example/1", snippet="s", rank=1,
                                  provider="tavily")])
        router = SearchRouter([gemini, tavily], env={})
        response = router.search("market size")
        self.assertEqual(response.provider, "tavily")
        self.assertEqual(len(response.results), 1)
        self.assertEqual([a.ok for a in response.attempts], [False, True])
        self.assertIn("quota", response.attempts[0].error)

    def test_unknown_provider_name_is_rejected(self):
        with self.assertRaises(ValueError):
            build_provider("bing")


class RequestContractTests(unittest.TestCase):
    def test_tavily_posts_query_and_key_in_body(self):
        with provider_server("synthetic_tavily_search_response.json") as server:
            provider = tavily(server)
            response = provider.search("zephyr analytics pricing", max_results=3)
            request = server.requests_to("/search")[0]
            payload = json.loads(request.body)
            self.assertEqual(request.method, "POST")
            self.assertEqual(payload["query"], "zephyr analytics pricing")
            self.assertEqual(payload["max_results"], 3)
            self.assertEqual(payload["api_key"], KEY)
            self.assertFalse(payload["include_answer"])
            self.assertEqual(response.provider, "tavily")
            self.assertEqual(len(response.results), 3)

    def test_tavily_parses_titles_urls_snippets_and_rank(self):
        with provider_server("synthetic_tavily_search_response.json") as server:
            response = tavily(server).search("q", max_results=3)
            first = response.results[0]
            self.assertEqual(first.url, "https://zephyr.example.com/pricing")
            self.assertEqual(first.title, "Zephyr Analytics - Pricing")
            self.assertIn("$29 per month", first.snippet)
            self.assertEqual([r.rank for r in response.results], [1, 2, 3])
            self.assertEqual(first.provider, "tavily")
            self.assertTrue(first.retrieved_at)

    def test_brave_sends_subscription_header_and_parses_web_results(self):
        envelope = fixture_envelope("synthetic_brave_search_response.json")
        routes = {"/res/v1/web/search": Route(200, json.dumps(envelope["body"]), "application/json"),
                  "/robots.txt": Route(200, "User-agent: *\nAllow: /\n", "text/plain")}
        with LocalServer(routes) as server:
            response = brave(server).search("zephyr analytics pricing", max_results=2)
            request = server.requests_to("/res/v1/web/search")[0]
            self.assertEqual(request.method, "GET")
            self.assertIn("q=zephyr", request.path)
            self.assertEqual(request.headers.get("x-subscription-token"), "brave-TESTKEY-000")
            self.assertEqual(len(response.results), 2)
            self.assertEqual(response.results[1].url, "https://northwind.example.org/features")

    def test_serper_sends_api_key_header_and_parses_organic(self):
        envelope = fixture_envelope("synthetic_serper_search_response.json")
        routes = {"/search": Route(200, json.dumps(envelope["body"]), "application/json"),
                  "/robots.txt": Route(200, "User-agent: *\nAllow: /\n", "text/plain")}
        with LocalServer(routes) as server:
            response = serper(server).search("zephyr analytics pricing", max_results=2)
            request = server.requests_to("/search")[0]
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.headers.get("x-api-key"), "serper-TESTKEY-000")
            self.assertEqual(json.loads(request.body)["q"], "zephyr analytics pricing")
            self.assertEqual(len(response.results), 2)
            self.assertEqual(response.results[0].url, "https://zephyr.example.com/pricing")

    def test_urls_are_normalised_and_duplicates_dropped(self):
        body = {"results": [
            {"title": "A", "url": "https://Example.com/pricing?utm_source=x&ref=y#top", "content": "a"},
            {"title": "A again", "url": "https://example.com/pricing", "content": "duplicate"},
            {"title": "B", "url": "https://example.org/features", "content": "b"},
        ]}
        routes = {"/search": Route(200, json.dumps(body), "application/json"),
                  "/robots.txt": Route(200, "User-agent: *\nAllow: /\n", "text/plain")}
        with LocalServer(routes) as server:
            response = tavily(server).search("q", max_results=5)
        self.assertEqual([r.url for r in response.results],
                         ["https://example.com/pricing", "https://example.org/features"])

    def test_max_results_is_capped(self):
        body = {"results": [{"title": f"r{i}", "url": f"https://e{i}.example.com/", "content": "x"}
                            for i in range(30)]}
        routes = {"/search": Route(200, json.dumps(body), "application/json"),
                  "/robots.txt": Route(200, "User-agent: *\nAllow: /\n", "text/plain")}
        with LocalServer(routes) as server:
            response = tavily(server).search("q", max_results=100)
        self.assertLessEqual(len(response.results), 20)


class RecordedFailureTests(unittest.TestCase):
    def test_recorded_tavily_401_is_an_auth_error(self):
        self.assertEqual(fixture_kind("recorded_tavily_search_401_2026-12-11.json"), "recorded")
        with provider_server("recorded_tavily_search_401_2026-12-11.json") as server:
            with self.assertRaises(ProviderError) as caught:
                tavily(server).search("q")
        self.assertEqual(caught.exception.code, "auth")
        self.assertEqual(caught.exception.http_status, 401)
        self.assertIn("rejected", caught.exception.message)

    def test_recorded_brave_422_is_a_bad_request(self):
        envelope = fixture_envelope("recorded_brave_search_422_2026-12-11.json")
        routes = {"/res/v1/web/search": Route(envelope["status"], json.dumps(envelope["body"]),
                                             "application/json"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            with self.assertRaises(ProviderError) as caught:
                brave(server).search("q")
        self.assertEqual(caught.exception.http_status, 422)
        self.assertEqual(caught.exception.code, "bad_request")

    def test_recorded_serper_403_is_an_auth_error(self):
        with provider_server("recorded_serper_search_403_2026-12-11.json", path="/search") as server:
            with self.assertRaises(ProviderError) as caught:
                serper(server).search("q")
        self.assertEqual(caught.exception.http_status, 403)
        self.assertEqual(caught.exception.code, "auth")

    def test_key_is_redacted_from_an_error_body(self):
        body = json.dumps({"message": f"invalid key {KEY}"})
        routes = {"/search": Route(403, body, "application/json"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            with self.assertRaises(ProviderError) as caught:
                tavily(server).search("q")
        self.assertNotIn(KEY, str(caught.exception))
        self.assertIn("[redacted]", str(caught.exception))

    def test_non_json_body_is_a_payload_error(self):
        routes = {"/search": Route(200, "<html>maintenance</html>", "text/html"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            with self.assertRaises(ProviderError) as caught:
                tavily(server).search("q")
        self.assertEqual(caught.exception.code, "bad_payload")

    def test_malformed_rows_are_dropped_not_repaired(self):
        body = {"results": [{"title": "no url"}, {"title": "", "url": "not a url"},
                            {"title": "ok", "url": "https://ok.example.com/x", "content": "fine"}]}
        routes = {"/search": Route(200, json.dumps(body), "application/json"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            response = tavily(server).search("q")
        self.assertEqual([r.url for r in response.results], ["https://ok.example.com/x"])

    def test_timeout_is_reported_as_a_timeout(self):
        routes = {"/search": Route(200, "{}", "application/json", delay=1.0),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            with self.assertRaises(ProviderError) as caught:
                tavily(server, timeout=0.2).search("q")
        self.assertEqual(caught.exception.code, "timeout")


class RetryTests(unittest.TestCase):
    def test_429_is_retried_and_honours_retry_after(self):
        envelope = fixture_envelope("synthetic_tavily_search_response.json")
        waits: list[float] = []
        routes = {"/search": [Route(429, "{}", "application/json", {"Retry-After": "0"}),
                              Route(200, json.dumps(envelope["body"]), "application/json")],
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            response = tavily(server, retries=2, sleep=fake_sleep(waits)).search("q", max_results=2)
        self.assertEqual(len(response.results), 2)
        self.assertEqual(len(server.requests_to("/search")), 2)
        self.assertTrue(all(w >= 0 for w in waits))

    def test_retries_exhausted_reports_rate_limited(self):
        routes = {"/search": Route(429, "{}", "application/json", {"Retry-After": "0"}),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            with self.assertRaises(ProviderError) as caught:
                tavily(server, retries=1).search("q")
        self.assertEqual(caught.exception.code, "rate_limited")
        self.assertEqual(caught.exception.http_status, 429)

    def test_server_error_is_retried_then_reported(self):
        routes = {"/search": Route(503, "down", "text/plain"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            with self.assertRaises(ProviderError) as caught:
                tavily(server, retries=1).search("q")
        self.assertEqual(caught.exception.code, "server_error")
        self.assertEqual(len(server.requests_to("/search")), 2)


class RouterTests(unittest.TestCase):
    def test_router_falls_back_to_the_next_provider(self):
        brave_envelope = fixture_envelope("synthetic_brave_search_response.json")
        routes = {"/search": Route(500, "boom", "text/plain"),
                  "/res/v1/web/search": Route(200, json.dumps(brave_envelope["body"]), "application/json"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            router = SearchRouter([tavily(server), brave(server)])
            response = router.search("q", max_results=2)
        self.assertEqual(response.provider, "brave")  # the provider that actually answered
        self.assertEqual(len(response.results), 2)
        self.assertEqual(response.attempts[0].provider, "tavily")
        self.assertFalse(response.attempts[0].ok)
        self.assertTrue(response.attempts[1].ok)

    def test_router_reports_every_failure_without_results(self):
        routes = {"/search": Route(500, "boom", "text/plain"),
                  "/res/v1/web/search": Route(500, "boom", "text/plain"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            router = SearchRouter([tavily(server), brave(server)])
            response = router.search("q")
        self.assertEqual(response.status, "error")
        self.assertEqual(response.results, [])
        self.assertIn("every configured search provider failed", response.note)
        self.assertEqual(len(response.attempts), 2)

    def test_router_keeps_an_empty_but_successful_answer(self):
        routes = {"/search": Route(200, json.dumps({"results": []}), "application/json"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            response = SearchRouter([tavily(server)]).search("q")
        self.assertEqual(response.status, "ok")
        self.assertEqual(response.results, [])
        self.assertIn("no results", response.note)

    def test_router_skips_unconfigured_providers(self):
        envelope = fixture_envelope("synthetic_serper_search_response.json")
        routes = {"/search": Route(200, json.dumps(envelope["body"]), "application/json"),
                  "/robots.txt": Route(200, "", "text/plain")}
        with LocalServer(routes) as server:
            router = SearchRouter([TavilyProvider(env={}), serper(server)])
            response = router.search("q", max_results=2)
        self.assertEqual(len(response.results), 2)
        self.assertEqual(response.attempts[0].error, "not configured")


if __name__ == "__main__":
    unittest.main()
