"""Semantic layer: evidence provenance, the store, and contradiction detection."""
import json
import unittest

from ai_engine.semantic import fit_backend
from ai_engine.semantic.contradiction import (
    contradiction_report,
    detect_contradictions,
    extract_metric_values,
)
from ai_engine.semantic.evidence import EvidenceError, EvidenceItem, EvidenceStore


def tfidf(texts):
    return fit_backend(texts, prefer="tfidf")


def item(claim, **kw):
    payload = {"source_url": "https://example.com/pricing", "retrieved_at": "2026-12-01",
               "confidence": 0.8, "status": "verified"}
    payload.update(kw)
    return EvidenceItem(claim=claim, **payload)


class EvidenceItemTests(unittest.TestCase):
    def test_source_url_is_required(self):
        with self.assertRaises(EvidenceError):
            EvidenceItem(claim="prices are high", source_url="", retrieved_at="2026-12-01")

    def test_non_http_source_is_refused(self):
        for bad in ("ftp://example.com/x", "example.com/pricing", "file:///etc/passwd"):
            with self.assertRaises(EvidenceError):
                EvidenceItem(claim="x", source_url=bad, retrieved_at="2026-12-01")

    def test_localhost_is_allowed_for_testing_our_own_app(self):
        item_ = item("the local build has no price", source_url="http://localhost:8000/pricing")
        self.assertEqual(item_.source_url, "http://localhost:8000/pricing")

    def test_confidence_must_be_a_probability(self):
        for bad in (-0.1, 1.5, "high", True):
            with self.assertRaises(EvidenceError):
                item("a claim", confidence=bad)

    def test_unknown_status_is_refused(self):
        with self.assertRaises(EvidenceError):
            item("a claim", status="probably-true")

    def test_inferred_claim_must_state_a_limitation(self):
        with self.assertRaises(EvidenceError):
            item("students want a cheaper plan", status="inferred")
        ok = item("students want a cheaper plan", status="inferred", limitations=["one forum thread"])
        self.assertEqual(ok.limitations, ["one forum thread"])
        self.assertFalse(ok.verified)

    def test_retrieved_at_is_validated_and_normalised(self):
        self.assertEqual(item("a", retrieved_at="2026-12-01").retrieved_at, "2026-12-01")
        self.assertEqual(item("b", retrieved_at="2026-12-01T10:30:00Z").retrieved_at, "2026-12-01T10:30:00")
        with self.assertRaises(EvidenceError):
            item("c", retrieved_at="last tuesday")

    def test_id_is_stable_for_the_same_claim_and_source(self):
        self.assertEqual(item("same claim").id, item("same claim").id)
        self.assertNotEqual(item("same claim").id, item("same claim", source_url="https://example.org/x").id)
        self.assertTrue(item("same claim").id.startswith("ev-"))

    def test_value_is_coerced_to_a_number(self):
        self.assertEqual(item("price", metric="price", value="19").value, 19.0)
        with self.assertRaises(EvidenceError):
            item("price", metric="price", value="cheap")

    def test_round_trip_through_dict(self):
        original = item("the Pro plan costs $19 per month", metric="price", value=19, segment="pro",
                        tags=["pricing"])
        restored = EvidenceItem.from_dict(original.as_dict())
        self.assertEqual(restored.as_dict(), original.as_dict())


class EvidenceStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = EvidenceStore([
            item("students want a cheaper plan", segment="students"),
            item("teams need single sign-on", segment="teams"),
            item("the pricing page hides the price", source_url="https://example.org/review",
                 status="inferred", limitations=["one review"]),
        ])

    def test_duplicates_are_skipped_not_counted_twice(self):
        self.assertEqual(len(self.store), 3)
        self.store.add(item("students want a cheaper plan", segment="students"))
        self.assertEqual(len(self.store), 3)
        self.assertEqual(self.store.duplicates_skipped, 1)

    def test_stats_report_the_mix_honestly(self):
        stats = self.store.stats()
        self.assertEqual((stats["total"], stats["verified"], stats["inferred"]), (3, 2, 1))
        self.assertAlmostEqual(stats["verified_share"], 0.667, places=3)
        self.assertEqual(stats["sources"], 2)
        self.assertEqual(stats["segments"], ["students", "teams"])

    def test_filter_by_status_and_segment(self):
        self.assertEqual(len(self.store.filter(status="verified")), 2)
        self.assertEqual(len(self.store.filter(segment="teams")), 1)
        self.assertEqual(self.store.filter(segment="nobody"), [])

    def test_semantic_search_finds_the_right_item(self):
        hits = self.store.search("does the page show a price?", k=1, backend=tfidf([i.claim for i in self.store]))
        self.assertEqual(len(hits), 1)
        self.assertIn("price", hits[0].text)
        self.assertTrue(hits[0].metadata["id"].startswith("ev-"))

    def test_json_round_trip_keeps_ids_and_flags(self):
        restored = EvidenceStore.from_json(self.store.to_json())
        self.assertEqual([i.id for i in restored], [i.id for i in self.store])
        self.assertEqual([i.status for i in restored], [i.status for i in self.store])
        self.assertEqual(json.loads(self.store.to_json())["items"][0]["source_url"], "https://example.com/pricing")

    def test_merge_and_sources(self):
        other = EvidenceStore([item("enterprise buyers ask for audit logs",
                                    source_url="https://example.net/post")])
        self.store.merge(other)
        self.assertEqual(len(self.store), 4)
        self.assertEqual(len(self.store.sources()), 3)

    def test_add_rejects_a_plain_dict(self):
        with self.assertRaises(EvidenceError):
            self.store.add({"claim": "not an item"})


class ContradictionTests(unittest.TestCase):
    def test_structured_metric_conflict_is_found(self):
        a = item("Pro plan costs 9 per month", metric="price", value=9)
        b = item("Pro plan costs 19 per month", metric="price", value=19,
                 source_url="https://example.org/review")
        found = detect_contradictions([a, b], backend=tfidf([a.claim, b.claim]))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].kind, "metric")
        self.assertEqual(found[0].severity, "high")
        self.assertEqual(found[0].preferred_id, a.id)

    def test_matching_values_are_not_a_contradiction(self):
        a = item("Pro plan costs 9 per month", metric="price", value=9)
        b = item("Pro plan costs 9 per month", metric="price", value=9,
                 source_url="https://example.org/review")
        self.assertEqual(detect_contradictions([a, b], backend=tfidf([a.claim, b.claim])), [])

    def test_price_in_text_is_enough_when_the_fields_are_empty(self):
        a = item("The Pro plan costs $9 per month on the pricing page")
        b = item("The Pro plan costs $19 per month, per a review",
                 source_url="https://example.org/review")
        found = detect_contradictions([a, b], backend=tfidf([a.claim, b.claim]))
        self.assertEqual([c.kind for c in found], ["numeric"])
        self.assertIn("9.0", found[0].rationale)

    def test_negation_between_similar_claims(self):
        a = item("the checkout flow works on mobile browsers")
        b = item("the checkout flow does not work on mobile browsers",
                 source_url="https://example.org/review")
        found = detect_contradictions([a, b], backend=tfidf([a.claim, b.claim]), similarity_threshold=0.5)
        self.assertTrue(found)
        self.assertEqual(found[0].kind, "negation")

    def test_unrelated_claims_do_not_contradict(self):
        a = item("students want a cheaper plan")
        b = item("enterprise buyers require audit logs", source_url="https://example.net/x")
        self.assertEqual(detect_contradictions([a, b], backend=tfidf([a.claim, b.claim])), [])

    def test_verified_wins_over_inferred_then_newer_wins(self):
        verified = item("the checkout is free", source_url="https://example.com/a")
        inferred = item("the checkout is not free", source_url="https://example.org/b",
                        status="inferred", limitations=["one tweet"])
        found = detect_contradictions([verified, inferred],
                                      backend=tfidf([verified.claim, inferred.claim]),
                                      similarity_threshold=0.5)
        self.assertEqual(found[0].preferred_id, verified.id)
        self.assertIn("verified", found[0].preferred_reason)

        older = item("the checkout is free", source_url="https://example.com/a", retrieved_at="2026-01-05")
        newer = item("the checkout is free", source_url="https://example.com/b", retrieved_at="2026-12-05")
        self.assertEqual(contradiction_report([older, newer])["contradictions"], [])

    def test_report_counts_by_kind_and_severity(self):
        a = item("Pro plan costs 9 per month", metric="price", value=9)
        b = item("Pro plan costs 19 per month", metric="price", value=19,
                 source_url="https://example.org/review")
        report = contradiction_report([a, b], backend=tfidf([a.claim, b.claim]))
        self.assertEqual(report["by_kind"], {"metric": 1})
        self.assertEqual(report["by_severity"], {"high": 1})
        self.assertEqual(report["needs_human_review"], 1)

    def test_extract_metric_values(self):
        found = extract_metric_values("costs $9/mo, 12% cheaper than EGP 1,200 and 40 percent faster")
        self.assertEqual(found["price"], [9.0, 1200.0])
        self.assertEqual(found["percent"], [12.0, 40.0])


if __name__ == "__main__":
    unittest.main()
