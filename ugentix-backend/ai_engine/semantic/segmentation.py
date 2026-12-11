"""Unsupervised customer segmentation from retrieved customer evidence.

Three real clusterers behind one call, chosen at runtime and named in the result:

* ``hdbscan``      - density based, when the package is installed (noise is a real outcome, and it is
                     reported instead of being forced into a segment);
* ``agglomerative`` - scikit-learn average-linkage cosine clustering, when scikit-learn is installed;
* ``greedy-cosine`` - a deterministic leader/merge pass in pure Python, when neither is installed.

Nothing here trains a model and nothing invents segments: if no cluster meets the minimum size the
result says so and leaves every item unassigned. Labels come from the cluster's own vocabulary, and the
confidence number is a stated heuristic (cohesion and size), not a calibrated probability. The ICP
hypotheses this produces are marked ``inferred`` with their limitations, because a cluster of retrieved
text is a lead, not a validated market segment.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Sequence

from .embeddings import EmbeddingBackend, cosine, fit_backend, tokenize

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "they", "have", "are", "was", "were", "but",
    "not", "you", "your", "its", "about", "very", "just", "can", "all", "any", "how", "when", "what",
    "which", "their", "there", "into", "more", "most", "also", "than", "them", "then", "out", "one",
    "two", "use", "used", "using", "get", "got", "has", "had", "will", "would", "could", "should",
    "does", "did", "been", "being", "because", "while", "where", "who", "whom", "our",
    "في", "من", "على", "ان", "أن", "هو", "هي", "مع", "عن", "ده", "دي", "اللي", "كان", "كانت", "بس",
    # generic price/purchase words: a segment label should name a subject, not the word "month"
    "cost", "costs", "costing", "month", "monthly", "per", "page", "pages", "review", "reviews",
    "plan", "plans", "price", "prices", "pricing", "paid", "free", "cheap", "expensive", "much",
    "many", "want", "wants", "need", "needs", "like", "would", "could", "really", "think", "thing",
    "says", "said", "according", "notes", "noted", "still", "even", "every", "after", "before",
}


@dataclass
class Segment:
    id: str
    label: str
    size: int
    share: float
    top_terms: list[str]
    exemplars: list[dict]
    cohesion: float
    confidence: float
    method: str
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "size": self.size,
            "share": round(self.share, 3),
            "top_terms": list(self.top_terms),
            "exemplars": list(self.exemplars),
            "cohesion": round(self.cohesion, 4),
            "confidence": self.confidence,
            "method": self.method,
            "notes": list(self.notes),
        }


@dataclass
class SegmentationResult:
    method: str
    backend: dict
    params: dict
    segments: list[Segment]
    noise_count: int
    noise_share: float
    labels: list[int]
    item_ids: list[str]
    texts: list[str]
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "method": self.method,
            "backend": dict(self.backend),
            "params": dict(self.params),
            "segments": [s.as_dict() for s in self.segments],
            "noise_count": self.noise_count,
            "noise_share": round(self.noise_share, 3),
            "labels": list(self.labels),
            "notes": list(self.notes),
        }

    def icp_hypotheses(self, min_size: int = 2) -> list[dict]:
        """Ranked, clearly-labelled hypotheses - not conclusions."""
        total = max(1, len(self.texts))
        hypotheses = []
        for segment in self.segments:
            if segment.size < min_size:
                continue
            cluster = int(segment.id.split("-")[-1])
            member_ids = [self.item_ids[i] for i, lab in enumerate(self.labels) if lab == cluster]
            hypotheses.append({
                "segment_id": segment.id,
                "segment": segment.label,
                "statement": (f"{segment.size} of {total} retrieved customer-evidence items cluster around "
                              f"{', '.join(segment.top_terms[:3]) or segment.label}"),
                "evidence_ids": member_ids,
                "size": segment.size,
                "share": round(segment.size / total, 3),
                "confidence": segment.confidence,
                "status": "inferred",
                "method": self.method,
                "limitations": [
                    "clustered from retrieved evidence, not a validated market segment",
                    "only as good as the retrieved sources; no demographic or firmographic data unless the evidence carried it",
                ],
            })
        hypotheses.sort(key=lambda h: (-h["confidence"], -h["size"], h["segment_id"]))
        return hypotheses


def _mean_pairwise_cosine(vectors: Sequence[Sequence[float]]) -> float:
    scores = [cosine(vectors[i], vectors[j])
              for i in range(len(vectors)) for j in range(i + 1, len(vectors))]
    return sum(scores) / len(scores) if scores else 0.0


def _greedy_threshold(vectors: Sequence[Sequence[float]]) -> float:
    """A threshold this corpus supports: its own mean pairwise cosine plus a margin.

    A fixed cosine cut cannot serve both backends (neural cosines run high, TF-IDF lower), so the pure
    Python clusterer reads the scale of its own vectors instead of guessing one.
    """
    return round(min(0.8, max(0.2, _mean_pairwise_cosine(vectors) + 0.15)), 3)


def _greedy_cosine(vectors: Sequence[Sequence[float]], threshold: float) -> list[int]:
    """Deterministic leader clustering: assign to the first leader at or above the cosine threshold."""
    labels: list[int] = []
    centroids: list[list[float]] = []
    for vec in vectors:
        best, best_score = -1, threshold
        for idx, centroid in enumerate(centroids):
            score = cosine(vec, centroid)
            if score >= best_score:
                best, best_score = idx, score
        if best >= 0:
            labels.append(best)
            centroid = centroids[best]
            merged = [a + b for a, b in zip(centroid, vec)]
            norm = math.sqrt(sum(x * x for x in merged)) or 1.0
            centroids[best] = [x / norm for x in merged]
        else:
            labels.append(len(centroids))
            centroids.append([float(x) for x in vec])
    return labels


def _top_terms(texts: Sequence[str], member_idx: Sequence[int], k: int = 3) -> list[str]:
    docs = [set(tokenize(t)) for t in texts]
    n = max(1, len(docs))
    df = Counter()
    for doc in docs:
        df.update(doc)
    tf = Counter()
    for i in member_idx:
        tf.update(tokenize(texts[i]))
    scores: dict[str, float] = {}
    for term, count in tf.items():
        if term in STOPWORDS or len(term) < 3 or term.isdigit():
            continue
        idf = math.log((1.0 + n) / (1.0 + df[term])) + 1.0
        scores[term] = (1.0 + math.log(count)) * idf
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [term for term, _ in ranked[:k]]


def _cohesion(vectors: Sequence[Sequence[float]], member_idx: Sequence[int]) -> float:
    if len(member_idx) < 2:
        return 1.0
    scores = []
    for a in range(len(member_idx)):
        for b in range(a + 1, len(member_idx)):
            scores.append(cosine(vectors[member_idx[a]], vectors[member_idx[b]]))
    return sum(scores) / len(scores) if scores else 0.0


def _confidence(cohesion: float, size: int) -> float:
    """Stated heuristic, not a probability: cohesion plus enough members to be a pattern."""
    return round(min(0.95, 0.35 + 0.35 * max(0.0, cohesion) + 0.30 * min(1.0, size / 6.0)), 3)


def _hdbscan_labels(vectors, min_cluster_size: int, min_samples: int):
    import numpy as np
    try:
        import hdbscan
        HDBSCAN = hdbscan.HDBSCAN
    except ImportError:  # scikit-learn ships the same algorithm from 1.3 on
        from sklearn.cluster import HDBSCAN  # type: ignore[assignment]

    clusterer = HDBSCAN(
        min_cluster_size=max(2, int(min_cluster_size)),
        min_samples=max(1, int(min_samples)),
        metric="euclidean",
        cluster_selection_method="eom",
    )
    return [int(x) for x in clusterer.fit_predict(np.asarray(vectors, dtype=float))]


def _agglomerative_labels(vectors, distance_threshold: float):
    import numpy as np
    from sklearn.cluster import AgglomerativeClustering

    model = AgglomerativeClustering(
        n_clusters=None,
        distance_threshold=float(distance_threshold),
        metric="cosine",
        linkage="average",
    )
    return [int(x) for x in model.fit_predict(np.asarray(vectors, dtype=float))]


def segment_texts(texts: Sequence[str], ids: Sequence[str] | None = None,
                  backend: EmbeddingBackend | None = None, min_cluster_size: int = 2,
                  min_samples: int = 1, distance_threshold: float = 0.35,
                  method: str = "auto") -> SegmentationResult:
    """Cluster customer-evidence text into candidate segments.

    ``method`` is ``auto`` (hdbscan -> agglomerative -> greedy), or one of those names to force it.
    """
    texts = [("" if t is None else str(t)) for t in texts]
    item_ids = list(ids) if ids is not None else [f"item-{i}" for i in range(len(texts))]
    if len(item_ids) != len(texts):
        raise ValueError("ids must have one entry per text")
    if method not in {"auto", "hdbscan", "agglomerative", "greedy-cosine"}:
        raise ValueError(f"unknown method {method!r}: use auto, hdbscan, agglomerative or greedy-cosine")

    backend = backend if backend is not None else fit_backend(texts or ["empty"])
    params = {"min_cluster_size": int(min_cluster_size), "min_samples": int(min_samples),
              "distance_threshold": float(distance_threshold)}
    notes: list[str] = []

    if len(texts) == 0:
        return SegmentationResult("none", backend.info.as_dict(), params, [], 0, 0.0, [], [], [],
                                  ["no evidence items: nothing to segment"])
    if len(texts) < 2:
        return SegmentationResult("none", backend.info.as_dict(), params, [], len(texts), 1.0, [-1], item_ids,
                                  texts, ["fewer than 2 items: a single item cannot form a segment"])

    vectors = backend.encode(texts)
    labels: list[int] = []
    used = "none"

    if method in {"auto", "hdbscan"}:
        try:
            labels = _hdbscan_labels(vectors, min_cluster_size, min_samples)
            used = "hdbscan"
            if not {x for x in labels if x >= 0}:
                notes.append("hdbscan found no cluster at this size; falling back to agglomerative clustering")
                labels, used = [], "none"
        except Exception as exc:  # not installed, or a version that refuses the data
            notes.append(f"hdbscan unavailable ({type(exc).__name__}: {exc})")
            labels, used = [], "none"

    if not labels and method in {"auto", "agglomerative"}:
        try:
            labels = _agglomerative_labels(vectors, distance_threshold)
            used = "agglomerative"
            sizes = Counter(lab for lab in labels if lab >= 0)
            if not sizes or max(sizes.values()) < max(2, int(min_cluster_size)):
                notes.append("agglomerative clustering found no group large enough at this threshold; "
                             "falling back to the greedy cosine clusterer")
                labels, used = [], "none"
        except Exception as exc:
            notes.append(f"agglomerative clustering unavailable ({type(exc).__name__}: {exc})")
            labels, used = [], "none"

    if not labels:
        greedy_threshold = _greedy_threshold(vectors)
        params["greedy_threshold"] = greedy_threshold
        labels = _greedy_cosine(vectors, greedy_threshold)
        used = "greedy-cosine"
        notes.append(f"using the deterministic greedy cosine clusterer (pure Python), "
                     f"threshold {greedy_threshold} from this corpus's own mean pairwise cosine")

    # drop clusters smaller than min_cluster_size into the noise bucket
    counts = Counter(labels)
    labels = [lab if lab >= 0 and counts[lab] >= max(2, int(min_cluster_size)) else -1 for lab in labels]

    present = [lab for lab in dict.fromkeys(labels) if lab >= 0]
    if not present:
        return SegmentationResult(used, backend.info.as_dict(), params, [], len(texts), 1.0, [-1] * len(texts),
                                  item_ids, texts,
                                  notes + ["no cluster met the minimum size; every item left unassigned "
                                           "rather than inventing a segment"])

    renumber = {old: new for new, old in enumerate(present)}
    labels = [renumber.get(lab, -1) for lab in labels]

    segments: list[Segment] = []
    ordered = sorted(range(len(present)), key=lambda k: (-sum(1 for l in labels if l == k), k))
    for order, cluster in enumerate(ordered):
        member_idx = [i for i, lab in enumerate(labels) if lab == cluster]
        centroid = [0.0] * len(vectors[0])
        for i in member_idx:
            for d, value in enumerate(vectors[i]):
                centroid[d] += value
        centroid = [x / len(member_idx) for x in centroid]
        ranked = sorted(member_idx, key=lambda i: (-cosine(vectors[i], centroid), i))
        terms = _top_terms(texts, member_idx)
        cohesion = _cohesion(vectors, member_idx)
        seg_notes = []
        if len(member_idx) < 3:
            seg_notes.append("small cluster: a lead to check, not a segment")
        if not terms:
            seg_notes.append("no distinctive vocabulary: label comes from the first example")
        segments.append(Segment(
            id=f"seg-{order}",
            label=" / ".join(terms[:3]) if terms else texts[member_idx[0]][:60],
            size=len(member_idx),
            share=len(member_idx) / len(texts),
            top_terms=terms,
            exemplars=[{"id": item_ids[i], "text": texts[i]} for i in ranked[:3]],
            cohesion=cohesion,
            confidence=_confidence(cohesion, len(member_idx)),
            method=used,
            notes=seg_notes,
        ))

    noise_count = sum(1 for lab in labels if lab < 0)
    return SegmentationResult(used, backend.info.as_dict(), params, segments, noise_count,
                              noise_count / len(texts), labels, item_ids, texts, notes)
