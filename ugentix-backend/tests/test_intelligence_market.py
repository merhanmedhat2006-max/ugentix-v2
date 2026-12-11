"""Market retrieval and segmentation: every claim keeps its evidence id, and no evidence means no answer."""
import unittest

from ai_engine.intelligence import market_rag


def _clustering_available() -> bool:
    """Market segmentation needs a clusterer: scikit-learn's HDBSCAN, or the standalone hdbscan package."""
    for name in ("sklearn", "hdbscan"):
        try:
            __import__(name)
            return True
        except ImportError:
            continue
    return False


CLUSTERING = _clustering_available()


def evidence():
    return [
        {"id": "e1", "url": "https://a.example/report", "title": "Pricing survey", "snippet": "customers say they care about price and speed, my order arrived late",
         "tier": "primary", "retrieved_at": "2026-12-10T10:00:00Z", "verified": True, "confidence": 0.8},
        {"id": "e2", "url": "https://b.example/blog", "title": "Buying habits", "snippet": "buyers compare price and speed before buying, customers wanted free delivery",
         "tier": "secondary", "retrieved_at": "2026-12-10T10:05:00Z", "verified": False, "confidence": 0.5},
        {"id": "e3", "url": "https://c.example/news", "title": "Enterprise rollout", "snippet": "customers ask for audit logs and compliance, users complain about setup",
         "tier": "secondary", "retrieved_at": "2026-12-10T10:07:00Z", "verified": True, "confidence": 0.6},
        {"id": "e4", "url": "https://d.example/post", "title": "Compliance needs", "snippet": "buyers need audit logs and compliance evidence, shoppers prefer self service",
         "tier": "secondary", "retrieved_at": "2026-12-10T10:09:00Z", "verified": False, "confidence": 0.5},
    ]


class MarketRagTests(unittest.TestCase):
    def test_no_evidence_is_reported_not_invented(self):
        out = market_rag.analyse([], questions=["pricing"])
        self.assertEqual(out["status"], "no_evidence")
        self.assertTrue(out["limitations"])
        self.assertEqual(out["segments"], [])

    def test_retrieval_returns_ids_and_provenance(self):
        out = market_rag.analyse(evidence(), questions=["price for small teams"])
        self.assertEqual(out["status"], "computed")
        hits = out["retrieval"][0]["hits"]
        self.assertTrue(hits)
        self.assertIn(hits[0]["evidence_id"], {row["id"] for row in evidence()})
        self.assertIn("retrieved_at", hits[0])
        self.assertIn("verified", hits[0])

    @unittest.skipUnless(CLUSTERING, "needs scikit-learn or hdbscan for market segmentation")
    def test_segments_and_hypotheses_carry_their_limits(self):
        out = market_rag.analyse(evidence(), questions=["price"])
        self.assertTrue(out["segments"])
        for hyp in out["icps"]:
            self.assertFalse(hyp["verified"])
            self.assertIn("hypothesis", hyp["limitation"])

    def test_positioning_points_at_evidence(self):
        out = market_rag.analyse(evidence(), questions=["price"])
        for row in out["positioning"]:
            self.assertIn("evidence_ids", row)
            self.assertFalse(row["verified"])

    def test_competitor_pages_are_never_sold_as_a_customer_group(self):
        rows = [
            {"id": "c1", "url": "https://github.com/a", "title": "scraper tool", "snippet": "a python scraping tool with api and documentation", "verified": True},
            {"id": "c2", "url": "https://b.example", "title": "Website Scraper", "snippet": "compare this platform and its features against alternatives", "verified": True},
            {"id": "c3", "url": "https://v.example", "title": "Our platform", "snippet": "our platform offers a free trial, book a demo, contact sales", "verified": True},
            {"id": "c4", "url": "https://d.example", "title": "Tool roundup", "snippet": "the best scraping software, tools, api and documentation", "verified": True},
        ]
        out = market_rag.analyse(rows, questions=["who buys this"])
        self.assertEqual(out["segments"], [])
        self.assertEqual(out["icps"], [])
        self.assertIn("none of the 4 sources", out["no_segment_reason"])
        self.assertGreaterEqual(out["voice"]["competitor"] + out["voice"]["vendor"], 3)
        self.assertTrue(out["topics"] or out["competitors"])

    @unittest.skipUnless(CLUSTERING, "needs scikit-learn or hdbscan for market segmentation")
    def test_a_buyer_voice_does_produce_segments(self):
        out = market_rag.analyse(evidence(), questions=["what do customers say"])
        self.assertGreaterEqual(out["voice"]["customer"], 3)
        self.assertTrue(out["segments"])

    def test_lexical_fallback_is_disclosed(self):
        out = market_rag.analyse(evidence(), questions=["price"])
        self.assertIn("backend", out["method"])
        if not out["method"]["neural"]:
            self.assertTrue(any("lexical" in line for line in out["limitations"]))


if __name__ == "__main__":
    unittest.main()
