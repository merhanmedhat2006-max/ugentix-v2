"""End-to-end tests for MarketIntelligence: the no-key path, the URL path, and the search path over a real socket.

No live provider API is called: the search path points a Tavily adapter at the local server, which serves a
labelled synthetic payload whose result URLs are the local pages themselves. No key is needed for that - the
adapter only checks that *a* key is configured.
"""
import json
import os
import unittest
from unittest import mock

from ai_engine.market import (
    SEARCH_UNAVAILABLE,
    MarketBrief,
    MarketError,
    MarketIntelligence,
)
from ai_engine.market import client as client_module
from ai_engine.market import extract as extract_module
from tests.market_support import LocalServer, Route, fixture_text

ALLOW_ALL = "User-agent: *\nAllow: /\n"


def routes_for(server_holder: list) -> dict:
    """Routes that use the server's own address, so search results can point back at it."""
    routes = {
        "/robots.txt": Route(200, ALLOW_ALL, "text/plain"),
        "/pricing": Route(200, fixture_text("synthetic_pricing_page.html")),
        "/article": Route(200, fixture_text("synthetic_article.html")),
        "/wall": Route(200, fixture_text("synthetic_login_wall.html")),
    }
    return routes


def env_for(server: LocalServer | None = None, **extra) -> dict:
    env = {"UGENTIX_FETCH_MIN_INTERVAL": "0", "UGENTIX_FETCH_ALLOW_PRIVATE": "1",
           "UGENTIX_FETCH_RENDER": "static", "UGENTIX_FETCH_TIMEOUT": "5"}
    if server is not None:
        env.update({"TAVILY_API_KEY": "tvly-LOCAL-test-key",
                    "UGENTIX_TAVILY_BASE_URL": server.base_url,
                    "UGENTIX_SEARCH_PROVIDERS": "tavily"})
    env.update(extra)
    return env


def search_body(urls: list[str]) -> dict:
    return {"query": "zephyr analytics pricing", "results": [
        {"title": f"result {i}", "url": url, "content": f"Snippet for {url}", "score": 0.9 - i / 10}
        for i, url in enumerate(urls)]}


class NoKeyTests(unittest.TestCase):
    def test_research_without_a_key_is_search_unavailable_and_empty(self):
        client = MarketIntelligence(env={})
        try:
            report = client.research(MarketBrief(product="Zephyr Analytics", category="product analytics"))
        finally:
            client.close()
        self.assertEqual(report.status, SEARCH_UNAVAILABLE)
        self.assertEqual(report.evidence, [])
        self.assertEqual(report.competitors, [])
        self.assertEqual(report.sources, [])
        self.assertTrue(any("research_from_urls" in note for note in report.notes))
        self.assertTrue(any("TAVILY_API_KEY" in note for note in report.notes))
        # the brief still produced queries; they were simply not run
        self.assertIn("Zephyr Analytics pricing", report.queries)

    def test_capabilities_name_every_missing_provider(self):
        client = MarketIntelligence(env={})
        try:
            caps = client.capabilities()
        finally:
            client.close()
        self.assertFalse(caps.search_available)
        missing = {entry.name for entry in caps.missing()}
        self.assertIn("search:tavily", missing)
        self.assertIn("search:brave", missing)
        self.assertIn("search:serper", missing)
        self.assertIn("search", missing)
        self.assertTrue(caps.evidence_available)
        text = caps.text_report()
        self.assertIn("MISS search:tavily", text)
        self.assertIn("What degrades", text)

    def test_report_dict_has_no_fabricated_content(self):
        client = MarketIntelligence(env={})
        try:
            payload = json.loads(client.research(MarketBrief(product="Zephyr")).to_json())
        finally:
            client.close()
        self.assertEqual(payload["evidence"]["items"], [])
        self.assertEqual(payload["competitors"], [])
        self.assertEqual(payload["sources"], [])
        self.assertEqual(payload["status"], SEARCH_UNAVAILABLE)


class UrlPathTests(unittest.TestCase):
    def test_supplied_urls_are_read_and_extracted(self):
        with LocalServer(routes_for([])) as server:
            client = MarketIntelligence(env=env_for())
            try:
                report = client.research_from_urls([server.url("/pricing"), server.url("/article")])
            finally:
                client.close()
        self.assertEqual(report.status, "ok")
        self.assertEqual(len(report.sources), 2)
        self.assertTrue(all(s.ok for s in report.sources))
        self.assertGreater(len(report.evidence), 3)
        names = {c.name for c in report.competitors}
        self.assertIn("Zephyr Analytics", names)
        zephyr = next(c for c in report.competitors if c.name == "Zephyr Analytics")
        self.assertTrue(zephyr.prices)
        self.assertTrue(all(item.source_url.startswith(server.base_url) for item in report.evidence))
        self.assertGreater(report.verified_share, 0)

    def test_refused_source_makes_the_report_partial(self):
        routes = routes_for([])
        routes["/robots.txt"] = Route(200, "User-agent: *\nDisallow: /private\n", "text/plain")
        routes["/private"] = Route(200, "<html><body><p>never read</p></body></html>")
        with LocalServer(routes) as server:
            client = MarketIntelligence(env=env_for())
            try:
                report = client.research_from_urls([server.url("/pricing"), server.url("/private")])
            finally:
                client.close()
        self.assertEqual(report.status, "partial")
        statuses = [s.status for s in report.sources]
        self.assertEqual(statuses, ["ok", "robots_disallowed"])
        self.assertNotIn("/private", server.paths())

    def test_login_wall_source_is_recorded_and_carries_no_evidence(self):
        with LocalServer(routes_for([])) as server:
            client = MarketIntelligence(env=env_for())
            try:
                report = client.research_from_urls([server.url("/wall")])
            finally:
                client.close()
        self.assertEqual(report.status, "no_sources")
        self.assertEqual(report.sources[0].status, "login_required")
        self.assertEqual(report.evidence, [])

    def test_max_sources_is_respected(self):
        with LocalServer(routes_for([])) as server:
            client = MarketIntelligence(env=env_for())
            try:
                report = client.research_from_urls([server.url("/pricing"), server.url("/article")],
                                                   brief=MarketBrief(max_sources=1))
            finally:
                client.close()
        self.assertEqual(len(report.sources), 1)

    def test_missing_evidence_layer_is_reported_not_swallowed(self):
        with LocalServer(routes_for([])) as server:
            client = MarketIntelligence(env=env_for())
            try:
                with mock.patch.object(extract_module, "evidence_module",
                                       side_effect=MarketError("semantic evidence layer missing")), \
                        mock.patch.object(client_module, "evidence_module",
                                          side_effect=MarketError("semantic evidence layer missing")):
                    report = client.research_from_urls([server.url("/pricing")])
                    caps = client.capabilities()
            finally:
                client.close()
        self.assertEqual(report.status, "error")
        self.assertTrue(any("evidence layer" in note for note in report.notes))
        entry = caps.by_name("evidence_layer")
        self.assertEqual(entry.status, "missing")


class SearchPathTests(unittest.TestCase):
    def test_search_results_are_fetched_and_extracted(self):
        with LocalServer(routes_for([])) as server:
            server.routes["/search"] = Route(200, json.dumps(
                search_body([server.url("/pricing"), server.url("/article"), server.url("/wall")])),
                "application/json")
            client = MarketIntelligence(env=env_for(server))
            try:
                brief = MarketBrief(product="Zephyr Analytics", queries=["zephyr analytics pricing"],
                                    max_results=3, max_sources=3, per_domain=3)
                report = client.research(brief)
            finally:
                client.close()
        self.assertEqual(report.queries, ["zephyr analytics pricing"])
        self.assertEqual(len(report.search), 1)
        self.assertEqual(report.search[0].provider, "tavily")
        self.assertEqual(len(report.sources), 3)
        self.assertEqual(report.status, "partial")  # the login-walled result could not be read
        self.assertGreater(len(report.evidence), 3)
        self.assertIn("Zephyr Analytics", {c.name for c in report.competitors})

    def test_per_domain_cap_drops_repeats_and_says_so(self):
        with LocalServer(routes_for([])) as server:
            server.routes["/search"] = Route(200, json.dumps(
                search_body([server.url("/pricing"), server.url("/article"), server.url("/pricing")])),
                "application/json")
            client = MarketIntelligence(env=env_for(server), max_per_domain=1)
            try:
                report = client.research(MarketBrief(product="Zephyr", queries=["q"], max_results=3))
            finally:
                client.close()
        self.assertEqual(len(report.sources), 1)
        self.assertTrue(any("already 1 sources" in note for note in report.notes))

    def test_brief_without_a_subject_does_nothing(self):
        client = MarketIntelligence(env={})
        try:
            report = client.research(MarketBrief())
        finally:
            client.close()
        self.assertEqual(report.status, SEARCH_UNAVAILABLE)  # no key takes precedence
        self.assertEqual(report.queries, [])

        with LocalServer(routes_for([])) as server:
            client = MarketIntelligence(env=env_for(server))
            try:
                report = client.research(MarketBrief())
            finally:
                client.close()
        self.assertEqual(report.status, "no_sources")
        self.assertEqual(report.queries, [])
        self.assertTrue(any("nothing to search for" in note for note in report.notes))

    def test_queries_are_built_deterministically_from_the_brief(self):
        brief = MarketBrief(product="Zephyr Analytics", category="product analytics",
                            competitors=["Northwind Metrics"], questions=["who is cheaper?"])
        self.assertEqual(brief.build_queries(), [
            "Zephyr Analytics pricing",
            "Zephyr Analytics features",
            "product analytics alternatives pricing",
            "Northwind Metrics pricing",
            "who is cheaper?",
        ])

    def test_failed_search_is_reported_without_results(self):
        with LocalServer(routes_for([])) as server:
            server.routes["/search"] = Route(500, "down", "text/plain")
            client = MarketIntelligence(env=env_for(server))
            try:
                report = client.research(MarketBrief(product="Zephyr", queries=["q"]))
            finally:
                client.close()
        self.assertEqual(report.status, "no_sources")
        self.assertEqual(report.evidence, [])
        self.assertTrue(any("search failed" in note for note in report.notes))


class ReportShapeTests(unittest.TestCase):
    def test_report_json_carries_provenance_capabilities_and_notes(self):
        with LocalServer(routes_for([])) as server:
            client = MarketIntelligence(env=env_for())
            try:
                report = client.research_from_urls([server.url("/pricing")])
            finally:
                client.close()
        payload = json.loads(report.to_json())
        self.assertEqual(payload["status"], "ok")
        self.assertIn("capabilities", payload)
        self.assertIn("evidence", payload)
        self.assertIn("stats", payload["evidence"])
        item = payload["evidence"]["items"][0]
        for key in ("id", "claim", "source_url", "retrieved_at", "confidence", "status", "limitations"):
            self.assertIn(key, item)
        summary = "\n".join(report.summary_lines())
        self.assertIn("status: ok", summary)
        self.assertIn("evidence:", summary)


if __name__ == "__main__":
    unittest.main()


class StoreSynthesisPromptTests(unittest.TestCase):
    def test_store_synthesis_prompt_contains_audit_and_numbered_sources(self):
        from app.routers.market import store_analysis
        from unittest.mock import Mock, patch
        from types import SimpleNamespace
        from ai_engine.llm.client import LLMConfig
        fake_report = SimpleNamespace(status="ok", notes=[], rendered_sources=[SimpleNamespace(number=1,url="https://source.example/a",tier="primary",quality_words="Primary",retrieved_at="2026-12-12",verified=1,inferred=0,quality_note="",line=lambda: "1. https://source.example/a")], generated_at="now", store=None, brief=SimpleNamespace(product="Shop",category=""), sources=[], competitors=[], evidence=[])
        fake_report.store = __import__("ai_engine.semantic.evidence", fromlist=["EvidenceStore"]).EvidenceStore()
        class FakeMarket:
            def research(self, brief):
                from ai_engine.market.client import MarketReport
                from ai_engine.market.client import MarketCapabilities, CapabilityEntry
                caps = MarketCapabilities(entries=[CapabilityEntry("search:stub", "backend", "available", "stub")])
                from ai_engine.semantic.evidence import EvidenceItem, EvidenceStore
                item = EvidenceItem(id="e1", claim="Checkout friction in shops", source_url="https://source.example/a", retrieved_at="2026-12-12", confidence=0.8, status="verified")
                fake = MarketReport(brief=brief,status="ok",store=EvidenceStore([item]),capabilities=caps)
                fake.rendered_sources = [SimpleNamespace(number=1,url="https://source.example/a",tier="primary",quality_words="Primary",retrieved_at="2026-12-12",verified=1,inferred=0,quality_note="",line=lambda: "1. https://source.example/a")]
                fake.status = "ok"
                return fake
            def close(self): pass
        fake_app = SimpleNamespace(application_id="a", application_name="Shop", target_url="https://shop.example")
        fake_db = Mock()
        fake_db.scalars.return_value = []
        fake_user = SimpleNamespace(user_id="u")
        captured = {}
        class FakeLLM:
            ready=True
            def __init__(self, config): pass
            def complete_json(self, system, prompt, **kwargs):
                captured["prompt"] = prompt
                return {"analysis":"Observed checkout issue [1]."}
        from contextlib import nullcontext
        with patch.dict(os.environ, {"GEMINI_API_KEY":"stub-test-key"}), patch("app.routers.market.get_app", return_value=fake_app), patch("app.routers.market.user_sims", return_value=[]), patch("ai_engine.market.client.MarketIntelligence", return_value=FakeMarket()), patch("app.routers.market.LLMClient", FakeLLM):
            result=store_analysis("a", user=fake_user, db=fake_db)
        self.assertIn("audit_findings", captured["prompt"])
        self.assertIn("numbered_sources", captured["prompt"])
        self.assertEqual(result["market"]["synthesis"], "Observed checkout issue [1].")
