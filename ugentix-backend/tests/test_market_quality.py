"""Source-quality tests: a first-time reader must not meet a content farm's chrome at the top of a report.

These pages are synthetic and use reserved example domains, so nothing here depends on a live site or a key.
"""
import unittest

from ai_engine.market import FetchResult, parse_html
from ai_engine.market.extract import ClaimExtractor, make_item, new_store
from ai_engine.market.quality import AGGREGATOR, PRIMARY, TRADE, WEAK, assess_source
from ai_engine.market.render import render_markdown

RETRIEVED = "2026-12-11T02:10:00+00:00"

FARM_HTML = """
<html><head><title>Checkout Abandonment Statistics 2026 | Free Templates</title>
<meta property="og:site_name" content="Free Templates Hub"></head>
<body>
<nav>Home Blog Pricing Contact &amp; Support</nav>
<p>Generate your Terms &amp; Conditions for free.</p>
<p>Download our free checklist and get started today.</p>
<p>Related posts: the best checkout tools of 2026, reviewed.</p>
<p>Sign up for our newsletter to receive more templates.</p>
<p>65% of ecommerce checkout flows score mediocre or worse for usability, per Baymard Institute's benchmark.</p>
<footer>Privacy Policy | Refund Policy | All rights reserved.</footer>
</body></html>
"""

RESEARCH_HTML = """
<html><head><title>Checkout usability benchmark 2026</title>
<meta name="author" content="Research Team">
<meta property="article:published_time" content="2026-11-02">
<script type="application/ld+json">{"@type":"Article","headline":"Checkout usability benchmark"}</script>
</head><body>
<p>The average documented cart abandonment rate is 70.22%, based on 50 studies, according to our 2026 benchmark.</p>
<p>In our survey of 1,200 shoppers, 42% said they abandoned because of a slow checkout, per the same study.</p>
<p>According to the report, 23.48 form elements are shown by default, and a fully functional checkout needs 12.</p>
</body></html>
"""


def page_for(html: str, url: str):
    page = parse_html(html, url)
    fetch = FetchResult(url=url, final_url=url, text=page.text, html=html, fetched_at=RETRIEVED, title=page.title)
    return page, fetch


class TierTests(unittest.TestCase):
    def test_a_keyword_and_template_site_is_weak(self):
        page, _ = page_for(FARM_HTML, "https://free-checkout-template.example.com/statistics")
        quality = assess_source("https://free-checkout-template.example.com/statistics", page)
        self.assertEqual(quality.tier, WEAK)
        self.assertTrue(quality.is_weak)
        self.assertTrue(quality.reasons)
        self.assertIn("weak source", quality.label)

    def test_the_organisation_that_publishes_the_research_is_primary(self):
        page, _ = page_for(RESEARCH_HTML, "https://baymard.com/research/checkout-usability")
        quality = assess_source("https://baymard.com/research/checkout-usability", page)
        self.assertEqual(quality.tier, PRIMARY)
        self.assertTrue(quality.is_strong)

    def test_an_attributed_article_is_a_trade_source_not_a_farm(self):
        page, _ = page_for(RESEARCH_HTML, "https://www.example-research.org/checkout-benchmark")
        quality = assess_source("https://www.example-research.org/checkout-benchmark", page)
        self.assertEqual(quality.tier, TRADE)

    def test_an_unattributed_restatement_is_an_aggregator(self):
        html = ("<html><head><title>Checkout stats</title></head><body>"
                "<p>Checkout abandonment is high and many stores lose money at the payment step every day.</p>"
                "<p>Mobile users abandon more often than desktop users in most markets this year.</p>"
                "</body></html>")
        page, _ = page_for(html, "https://some-listicle.example.com/checkout-stats")
        self.assertEqual(assess_source("https://some-listicle.example.com/checkout-stats", page).tier, AGGREGATOR)


class ClaimFilteringTests(unittest.TestCase):
    def test_calls_to_action_and_related_posts_never_become_claims(self):
        page, fetch = page_for(FARM_HTML, "https://free-checkout-template.example.com/statistics")
        claims = [i.claim for i in ClaimExtractor().from_page(fetch, page)]
        joined = " ".join(claims).lower()
        for chrome in ("generate your terms", "download our free checklist", "related posts",
                       "sign up for our newsletter", "privacy policy", "all rights reserved"):
            self.assertNotIn(chrome, joined)
        self.assertTrue(any("65% of ecommerce checkout flows" in c for c in claims), claims)

    def test_a_claim_from_a_weak_page_says_so(self):
        page, fetch = page_for(FARM_HTML, "https://free-checkout-template.example.com/statistics")
        items = ClaimExtractor().from_page(fetch, page)
        self.assertTrue(items)
        for item in items:
            self.assertIn(f"source:{WEAK}", item.tags)
            self.assertTrue(any("weak source" in limit for limit in item.limitations), item.limitations)
            self.assertLessEqual(item.confidence, 0.35)


class RenderOrderTests(unittest.TestCase):
    def _items(self):
        strong = make_item(claim="The average documented cart abandonment rate is 70.22%, per the 2026 benchmark.",
                           source_url="https://baymard.com/research/checkout-usability", retrieved_at=RETRIEVED,
                           confidence=0.9, status="verified", quote="70.22%", tags=["market", f"source:{PRIMARY}"])
        weak = make_item(claim="Most checkouts are bad, according to a template site.",
                         source_url="https://free-checkout-template.example.com/statistics", retrieved_at=RETRIEVED,
                         confidence=0.3, status="verified", quote="most checkouts are bad",
                         limitations=["weak source: the host is a template site"],
                         tags=["market", f"source:{WEAK}"])
        return strong, weak

    def test_strong_sources_are_printed_before_weak_ones(self):
        strong, weak = self._items()
        report = type("R", (), {"status": "ok", "generated_at": RETRIEVED, "queries": [], "sources": [],
                                "evidence": [weak, strong], "competitors": [], "notes": [], "brief": None})()
        text = render_markdown(report)
        self.assertLess(text.index("70.22%"), text.index("template site"))
        self.assertIn("weak source", text)

    def test_the_source_list_states_the_tier(self):
        strong, weak = self._items()
        report = type("R", (), {"status": "ok", "generated_at": RETRIEVED, "queries": [], "sources": [],
                                "evidence": [strong, weak], "competitors": [], "notes": [], "brief": None})()
        text = render_markdown(report)
        sources = text.split("## Sources", 1)[1]
        self.assertIn("primary source", sources)
        self.assertIn("weak source", sources)

    def test_an_aggregator_claim_is_labelled_in_the_claim_line(self):
        agg = make_item(claim="Checkout abandonment sits near seventy percent across markets.",
                        source_url="https://some-listicle.example.com/checkout-stats", retrieved_at=RETRIEVED,
                        confidence=0.45, status="verified", quote="near seventy percent",
                        tags=["market", f"source:{AGGREGATOR}"])
        report = type("R", (), {"status": "ok", "generated_at": RETRIEVED, "queries": [], "sources": [],
                                "evidence": [agg], "competitors": [], "notes": [], "brief": None})()
        text = render_markdown(report)
        self.assertIn(", aggregator)", text)


class StoreTests(unittest.TestCase):
    def test_weak_items_still_reach_the_store(self):
        page, fetch = page_for(FARM_HTML, "https://free-checkout-template.example.com/statistics")
        store = new_store(ClaimExtractor().from_page(fetch, page))
        self.assertGreater(store.stats()["total"], 0)


if __name__ == "__main__":
    unittest.main()
