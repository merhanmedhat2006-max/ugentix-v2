"""Semantic layer: customer-evidence segmentation, ICP hypotheses and the capability report."""
import json
import unittest

from ai_engine.semantic import fit_backend, neural_available
from ai_engine.semantic.capabilities import (
    AVAILABLE,
    DEGRADED,
    MISSING,
    capability_report,
)
from ai_engine.semantic.evidence import EvidenceItem, EvidenceStore
from ai_engine.semantic.segmentation import segment_texts

TEXTS = [
    "I want a cheap plan because my student budget is tight",
    "student pricing is too expensive for a student budget",
    "an affordable student discount would decide it for me",
    "we need single sign-on and audit logs for compliance",
    "enterprise compliance requires sso and audit logs",
    "audit logs and sso are required by our enterprise security team",
]
IDS = [f"ev-{i:02d}" for i in range(len(TEXTS))]


def backend(texts=None):
    return fit_backend(texts or TEXTS, prefer="tfidf")


class SegmentationTests(unittest.TestCase):
    def test_segments_are_found_with_an_honest_method_name(self):
        result = segment_texts(TEXTS, ids=IDS, backend=backend())
        self.assertIn(result.method, {"hdbscan", "agglomerative", "greedy-cosine"})
        self.assertTrue(result.segments)
        self.assertEqual(sum(s.size for s in result.segments) + result.noise_count, len(TEXTS))
        for segment in result.segments:
            self.assertTrue(segment.label)
            self.assertTrue(segment.exemplars)
            self.assertTrue(0.0 <= segment.confidence <= 1.0)
            self.assertEqual(segment.method, result.method)

    def test_labels_come_from_the_members_own_vocabulary(self):
        result = segment_texts(TEXTS, ids=IDS, backend=backend())
        for segment in result.segments:
            self.assertTrue(segment.top_terms, segment.as_dict())
            joined = " ".join(segment.exemplars[0]["text"].lower().split())
            self.assertTrue(any(term in joined for term in segment.top_terms), segment.top_terms)

    def test_two_clear_groups_are_separated(self):
        result = segment_texts(TEXTS, ids=IDS, backend=backend())
        labels = result.labels
        student = {0, 1, 2}
        team = {3, 4, 5}
        same = lambda group: len({labels[i] for i in group}) == 1
        self.assertTrue(same(student) or same(team), labels)
        if same(student) and same(team):
            self.assertNotEqual(labels[0], labels[3])

    def test_clustering_is_deterministic(self):
        first = segment_texts(TEXTS, ids=IDS, backend=backend())
        second = segment_texts(TEXTS, ids=IDS, backend=backend())
        self.assertEqual(first.labels, second.labels)
        self.assertEqual([s.label for s in first.segments], [s.label for s in second.segments])

    def test_an_outlier_becomes_reported_noise_not_a_segment(self):
        texts = TEXTS + ["the login page returns a 500 error after a password reset"]
        result = segment_texts(texts, ids=[f"ev-{i}" for i in range(len(texts))], backend=backend(texts))
        self.assertGreaterEqual(result.noise_count, 1)
        self.assertTrue(all(s.size >= 2 for s in result.segments))
        self.assertAlmostEqual(result.noise_share, result.noise_count / len(texts), places=3)

    def test_a_single_item_is_not_a_segment(self):
        result = segment_texts(["one lonely review"], backend=backend(["one lonely review"]))
        self.assertEqual((result.method, result.segments, result.noise_count), ("none", [], 1))
        self.assertIn("cannot form a segment", " ".join(result.notes))

    def test_no_evidence_is_reported_not_invented(self):
        result = segment_texts([], backend=backend())
        self.assertEqual(result.segments, [])
        self.assertEqual(result.noise_count, 0)
        self.assertIn("nothing to segment", " ".join(result.notes))

    def test_forced_greedy_path_is_real_and_labelled(self):
        result = segment_texts(TEXTS, ids=IDS, backend=backend(), method="greedy-cosine")
        self.assertEqual(result.method, "greedy-cosine")
        self.assertTrue(result.segments)
        self.assertIn("greedy_threshold", result.params)
        self.assertEqual(sum(s.size for s in result.segments) + result.noise_count, len(TEXTS))

    def test_unknown_method_is_refused(self):
        with self.assertRaises(ValueError):
            segment_texts(TEXTS, backend=backend(), method="kmeans-by-vibes")

    def test_icp_hypotheses_are_labelled_inferred_with_their_limits(self):
        result = segment_texts(TEXTS, ids=IDS, backend=backend())
        hypotheses = result.icp_hypotheses()
        self.assertTrue(hypotheses)
        for hypothesis in hypotheses:
            self.assertEqual(hypothesis["status"], "inferred")
            self.assertTrue(hypothesis["limitations"])
            self.assertTrue(set(hypothesis["evidence_ids"]).issubset(set(IDS)))
            self.assertTrue(0.0 <= hypothesis["confidence"] <= 1.0)
        scores = [(h["confidence"], h["size"]) for h in hypotheses]
        self.assertEqual(scores, sorted(scores, reverse=True))

    @unittest.skipUnless(neural_available()[0], "sentence-transformers is not installed here")
    def test_neural_backend_segments_meaning_when_the_model_loads(self):
        neural = fit_backend(TEXTS, prefer="neural")
        if neural.info.kind != "neural":
            self.skipTest(f"neural model could not be loaded here: {neural.info.reason}")
        result = segment_texts(TEXTS, ids=IDS, backend=neural)
        self.assertTrue(result.segments)
        self.assertEqual(sum(s.size for s in result.segments) + result.noise_count, len(TEXTS))


class EvidenceToSegmentTests(unittest.TestCase):
    def test_hypotheses_point_back_at_stored_evidence(self):
        items = [
            EvidenceItem(claim=TEXTS[i], source_url=f"https://example.com/review/{i}", retrieved_at="2026-12-01",
                         confidence=0.7, status="inferred", limitations=["one public review"])
            for i in range(len(TEXTS))
        ]
        store = EvidenceStore(items)
        embedder = backend()
        result = segment_texts([i.claim for i in store], ids=[i.id for i in store], backend=embedder)
        for hypothesis in result.icp_hypotheses():
            for evidence_id in hypothesis["evidence_ids"]:
                self.assertIsNotNone(store.get(evidence_id))
        self.assertEqual(store.stats()["total"], len(TEXTS))


class CapabilityReportTests(unittest.TestCase):
    def test_missing_llm_credentials_are_reported_with_the_consequence(self):
        report = capability_report(env={})
        llm = report.by_name("llm_credentials")
        self.assertEqual(llm.status, MISSING)
        self.assertIn("GEMINI_API_KEY", llm.detail)
        self.assertIn("rule-based", llm.degrades)
        self.assertTrue(any("llm_credentials" in note for note in report.degradation_notes()))

    def test_a_configured_credential_is_never_echoed(self):
        secret = "AIzaSUPERSECRETKEYVALUE"
        report = capability_report(env={"GEMINI_API_KEY": secret})
        llm = report.by_name("llm_credentials")
        self.assertEqual(llm.status, AVAILABLE)
        self.assertIn("GEMINI_API_KEY", llm.detail)
        self.assertIn(f"({len(secret)} chars)", llm.detail)
        for blob in (report.text_report(), report.to_json(), json.dumps(report.as_dict())):
            self.assertNotIn(secret, blob)

    def test_search_providers_are_reported_one_by_one(self):
        report = capability_report(env={"TAVILY_API_KEY": "tvly-test"})
        self.assertEqual(report.by_name("search:tavily").status, AVAILABLE)
        self.assertEqual(report.by_name("search:serpapi").status, MISSING)
        self.assertIn("explicit URLs", report.by_name("search:serpapi").degrades)

    def test_embeddings_entry_does_not_load_a_model_unless_asked(self):
        entry = capability_report(env={}).by_name("embeddings")
        self.assertIn(entry.status, {AVAILABLE, DEGRADED})
        self.assertTrue("model not loaded" in entry.detail or "TF-IDF" in entry.detail, entry.detail)

    def test_packages_are_reported_with_a_fallback_note_when_missing(self):
        report = capability_report(env={})
        for name in ("cluster:hdbscan", "cluster:sklearn", "graph:networkx", "optimizer:ortools",
                     "web_extraction", "http_client"):
            entry = report.by_name(name)
            self.assertIsNotNone(entry, name)
            self.assertIn(entry.status, {AVAILABLE, MISSING})
            if entry.status == MISSING:
                self.assertTrue(entry.degrades, name)

    def test_counts_and_json_add_up(self):
        report = capability_report(env={})
        payload = report.as_dict()
        self.assertEqual(sum(payload["counts"].values()), len(report.capabilities))
        self.assertEqual(json.loads(report.to_json())["capabilities"], payload["capabilities"])
        self.assertTrue(report.text_report().startswith("UGENTIX capability report"))


if __name__ == "__main__":
    unittest.main()
