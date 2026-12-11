"""Semantic layer: embedding backends and retrieval.

These tests run with whatever backend this machine can build. The TF-IDF tests always run (that path is
pure Python plus an optional scikit-learn import); the neural tests run when sentence-transformers and its
model are actually available, and skip loudly otherwise instead of pretending to cover that path.
"""
import unittest
from unittest import mock

from ai_engine.semantic import embeddings
from ai_engine.semantic.embeddings import (
    EmbeddingNotFittedError,
    cosine,
    fit_backend,
    get_backend,
    neural_available,
    reset_cache,
)
from ai_engine.semantic.similarity import SemanticIndex, rank_by_similarity

CORPUS = [
    "the pricing page does not show a price until checkout",
    "checkout button does nothing when clicked on mobile",
    "sign up form asks for a phone number and rejects a valid one",
    "the dashboard charts load slowly on a weak connection",
    "search results page shows items from the wrong category",
]


def tfidf(texts=None):
    return fit_backend(texts or CORPUS, prefer="tfidf")


class BackendTests(unittest.TestCase):
    def setUp(self):
        reset_cache()

    def test_tfidf_is_fitted_and_deterministic(self):
        a, b = tfidf(), tfidf()
        self.assertTrue(a.fitted)
        first = a.encode(CORPUS)
        second = a.encode(CORPUS)
        self.assertEqual(first, second)
        self.assertEqual(first, b.encode(CORPUS))
        self.assertEqual(len(first), len(CORPUS))
        self.assertTrue(all(len(v) == a.info.dimension for v in first))

    def test_tfidf_refuses_to_encode_before_fitting(self):
        backend = get_backend(prefer="tfidf")
        self.assertFalse(backend.fitted)
        self.assertEqual(backend.info.dimension, 0)
        with self.assertRaises(EmbeddingNotFittedError):
            backend.encode(["anything"])

    def test_tfidf_says_it_is_the_lexical_fallback_and_names_its_implementation(self):
        backend = tfidf()
        info = backend.info
        self.assertIn(info.name, {"tfidf-sklearn", "tfidf-pure"})
        self.assertEqual(info.kind, "lexical")
        self.assertTrue(info.degraded)
        self.assertTrue(info.deterministic)
        self.assertGreater(info.dimension, 0)
        self.assertIn("tf-idf", info.model)
        self.assertIn("fallback", info.summary())

    def test_tfidf_ranks_related_text_above_unrelated_text(self):
        texts = ["cheap plan for students with a student discount",
                 "enterprise single sign-on audit logs"]
        backend = tfidf(texts)
        related = backend.similarity("student discount pricing", texts[0])
        unrelated = backend.similarity("student discount pricing", texts[1])
        self.assertGreater(related, unrelated)

    def test_empty_corpus_is_refused_instead_of_producing_a_vocabulary_from_nothing(self):
        with self.assertRaises(ValueError):
            fit_backend([], prefer="tfidf")

    def test_unknown_backend_name_is_refused(self):
        with self.assertRaises(ValueError):
            get_backend(prefer="magic-vectors")

    def test_unusable_neural_backend_degrades_and_records_why(self):
        reset_cache()
        with mock.patch.object(embeddings, "load_sentence_transformer",
                               side_effect=RuntimeError("model download blocked by the network")):
            backend = fit_backend(CORPUS, prefer="neural")
        self.assertEqual(backend.info.kind, "lexical")
        self.assertTrue(backend.info.degraded)
        self.assertIn("model download blocked by the network", backend.info.reason)
        self.assertIn("requested explicitly", backend.info.reason)
        self.assertTrue(backend.fitted)
        self.assertEqual(len(backend.encode(CORPUS)), len(CORPUS))

    @unittest.skipUnless(neural_available()[0], "sentence-transformers is not installed here")
    def test_neural_backend_encodes_meaning_when_the_model_loads(self):
        backend = fit_backend(CORPUS, prefer="neural")
        if backend.info.kind != "neural":
            self.skipTest(f"neural model could not be loaded here: {backend.info.reason}")
        self.assertFalse(backend.info.degraded)
        self.assertGreater(backend.info.dimension, 0)
        vectors = backend.encode(CORPUS)
        self.assertEqual(len(vectors), len(CORPUS))
        self.assertTrue(all(len(v) == backend.info.dimension for v in vectors))
        close = backend.similarity("there is no price on the product page",
                                   "the price only appears at checkout")
        far = backend.similarity("there is no price on the product page",
                                 "the sign up form rejects a valid phone number")
        self.assertGreater(close, far)


class SimilarityTests(unittest.TestCase):
    def test_cosine_edge_cases(self):
        self.assertEqual(cosine([0.0, 0.0], [1.0, 1.0]), 0.0)
        self.assertEqual(cosine([], []), 0.0)
        self.assertEqual(cosine([1.0], [1.0, 2.0]), 0.0)
        self.assertAlmostEqual(cosine([1.0, 0.0], [1.0, 0.0]), 1.0, places=6)
        self.assertAlmostEqual(cosine([1.0, 0.0], [0.0, 1.0]), 0.0, places=6)

    def test_search_returns_best_first_and_respects_k(self):
        index = SemanticIndex(CORPUS, backend=tfidf())
        hits = index.search("price is missing on the pricing page", k=3)
        self.assertEqual(len(hits), 3)
        self.assertIn("pricing", hits[0].text)
        self.assertEqual([h.score for h in hits], sorted([h.score for h in hits], reverse=True))

    def test_search_on_nothing_is_empty_not_an_error(self):
        self.assertEqual(SemanticIndex([], backend=tfidf()).search("price"), [])
        self.assertEqual(SemanticIndex(CORPUS, backend=tfidf()).search("price", k=0), [])

    def test_metadata_must_line_up_with_texts(self):
        with self.assertRaises(ValueError):
            SemanticIndex(["a text", "another text"], backend=tfidf(), metadata=[{"id": "one"}])

    def test_nearest_excludes_the_item_itself(self):
        index = SemanticIndex(CORPUS, backend=tfidf())
        hits = index.nearest(1, k=2)
        self.assertEqual(len(hits), 2)
        self.assertNotIn(1, [h.index for h in hits])
        with self.assertRaises(IndexError):
            index.nearest(99)

    def test_near_duplicates_are_grouped(self):
        texts = CORPUS + ["checkout button does nothing when clicked on mobile"]
        index = SemanticIndex(texts, backend=tfidf())
        groups = index.duplicate_groups(threshold=0.95)
        self.assertTrue(any(set(g) == {1, 5} for g in groups), groups)

    def test_rank_by_similarity_convenience(self):
        hits = rank_by_similarity("phone number rejected", CORPUS, backend=tfidf(), k=1)
        self.assertEqual(len(hits), 1)
        self.assertIn("phone", hits[0].text)


if __name__ == "__main__":
    unittest.main()


class FallbackChainTests(unittest.TestCase):
    """The fallback chain has to be real, not decorative: force each rung and check it holds."""

    def setUp(self):
        reset_cache()

    def test_pure_python_tfidf_is_used_when_scikit_learn_is_absent(self):
        with mock.patch.object(embeddings, "sklearn_available", return_value=(False, "sklearn not installed")):
            backend = fit_backend(CORPUS, prefer="tfidf")
        self.assertEqual(backend.info.name, "tfidf-pure")
        self.assertIn("scikit-learn unavailable", backend.info.reason)
        vectors = backend.encode(CORPUS)
        self.assertEqual(len(vectors), len(CORPUS))
        self.assertGreater(backend.info.dimension, 0)
        hits = SemanticIndex(CORPUS, backend=backend).search("checkout button does nothing", k=1)
        self.assertIn("checkout", hits[0].text)

    def test_neural_failure_with_sklearn_missing_still_degrades_to_pure_python(self):
        with mock.patch.object(embeddings, "load_sentence_transformer", side_effect=ImportError("no torch")), \
                mock.patch.object(embeddings, "sklearn_available", return_value=(False, "sklearn not installed")):
            backend = fit_backend(CORPUS, prefer="auto")
        self.assertEqual(backend.info.name, "tfidf-pure")
        self.assertIn("no torch", backend.info.reason)
        self.assertIn("scikit-learn unavailable", backend.info.reason)
