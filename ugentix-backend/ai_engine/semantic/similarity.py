"""Semantic similarity, retrieval and near-duplicate detection on top of a backend.

Everything here works with plain Python lists of floats, so it runs with or without numpy and with
either embedding backend. Similarity is cosine, which is what both backends are normalised for.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from .embeddings import EmbeddingBackend, cosine, fit_backend


@dataclass
class SearchHit:
    index: int
    score: float
    text: str
    metadata: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"index": self.index, "score": round(self.score, 6), "text": self.text,
                "metadata": dict(self.metadata)}


@dataclass
class PairScore:
    a: int
    b: int
    score: float

    def as_dict(self) -> dict:
        return {"a": self.a, "b": self.b, "score": round(self.score, 6)}


class SemanticIndex:
    """A fitted corpus you can query. Built once per document set, then searched many times."""

    def __init__(self, texts: Sequence[str], backend: EmbeddingBackend | None = None,
                 metadata: Sequence[dict] | None = None):
        self.texts = [("" if t is None else str(t)) for t in texts]
        if metadata is not None and len(metadata) != len(self.texts):
            raise ValueError("metadata must have one entry per text")
        self.metadata = [dict(m or {}) for m in metadata] if metadata is not None else [{} for _ in self.texts]
        self.backend = backend if backend is not None else fit_backend(self.texts)
        if not self.backend.fitted:
            self.backend.fit(self.texts)
        self.vectors = self.backend.encode(self.texts) if self.texts else []

    def __len__(self) -> int:
        return len(self.texts)

    def search(self, query: str, k: int = 5, min_score: float = 0.0) -> list[SearchHit]:
        """Top-k most similar items to ``query``, best first. Ties break on the lower index."""
        if not self.texts or k <= 0:
            return []
        qvec = self.backend.encode_one(query)
        scored = [SearchHit(i, cosine(qvec, vec), self.texts[i], self.metadata[i])
                  for i, vec in enumerate(self.vectors)]
        hits = [h for h in scored if h.score > 0.0 and h.score >= min_score]
        hits.sort(key=lambda h: (-h.score, h.index))
        return hits[:k]

    def nearest(self, index: int, k: int = 5) -> list[SearchHit]:
        """Items most similar to item ``index`` (excluding itself)."""
        if not self.texts or not (0 <= index < len(self.texts)):
            raise IndexError(f"no item at index {index}")
        vec = self.vectors[index]
        scored = [SearchHit(i, cosine(vec, other), self.texts[i], self.metadata[i])
                  for i, other in enumerate(self.vectors) if i != index]
        scored.sort(key=lambda h: (-h.score, h.index))
        return scored[:k]

    def similar_pairs(self, threshold: float = 0.8, limit: int | None = None) -> list[PairScore]:
        """Every pair at or above ``threshold``, strongest first."""
        pairs: list[PairScore] = []
        for i in range(len(self.vectors)):
            for j in range(i + 1, len(self.vectors)):
                score = cosine(self.vectors[i], self.vectors[j])
                if score >= threshold:
                    pairs.append(PairScore(i, j, score))
        pairs.sort(key=lambda p: (-p.score, p.a, p.b))
        return pairs[:limit] if limit else pairs

    def duplicate_groups(self, threshold: float = 0.95) -> list[list[int]]:
        """Groups of near-identical items (union of the pairs above the threshold)."""
        parent = list(range(len(self.vectors)))

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(x: int, y: int) -> None:
            rx, ry = find(x), find(y)
            if rx != ry:
                parent[max(rx, ry)] = min(rx, ry)

        for pair in self.similar_pairs(threshold):
            union(pair.a, pair.b)
        groups: dict[int, list[int]] = {}
        for i in range(len(self.vectors)):
            groups.setdefault(find(i), []).append(i)
        return [sorted(g) for g in groups.values() if len(g) > 1]

    def centroid(self) -> list[float]:
        if not self.vectors:
            return []
        dim = len(self.vectors[0])
        total = [0.0] * dim
        for vec in self.vectors:
            for i, value in enumerate(vec):
                total[i] += value
        return [x / len(self.vectors) for x in total]

    def as_dict(self) -> dict:
        return {"size": len(self.texts), "backend": self.backend.info.as_dict(),
                "texts": self.texts, "metadata": self.metadata}


def rank_by_similarity(query: str, texts: Sequence[str], backend: EmbeddingBackend | None = None,
                       k: int = 5) -> list[SearchHit]:
    """Convenience one-shot retrieval over a small list."""
    index = SemanticIndex(texts, backend=backend)
    return index.search(query, k=k)
