"""Contradiction detection between evidence items, and a defensible pick when two sources disagree.

Two deterministic checks, both explainable:

* structured/numeric: two items that talk about the same metric (``metric``/``value`` fields, or a price
  or percentage found in the claim text) and give different numbers;
* textual: two highly similar claims where one is negated and the other is not, or where one uses the
  opposite of an antonym pair (free/paid, works/broken, ...).

Every contradiction carries the ids of both items, the reason it fired, and a suggested winner: a
verified claim beats an inferred one, then higher confidence, then the more recent retrieval. The
suggestion is a default for a human to accept, not a silent overwrite.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Sequence

from .embeddings import EmbeddingBackend, cosine, tokenize
from .evidence import EvidenceItem
from .similarity import SemanticIndex

NEGATION_CUES = (
    "not", "no", "never", "none", "cannot", "cant", "fails", "failed", "failing", "missing",
    "absent", "without", "lacks", "broken", "unsupported", "unavailable",
    "لا", "غير", "مش", "بدون", "ليس", "مفيش",
)
NEGATION_RE = re.compile(r"n['\u2019]t\b|\bnot\b|\bno\b|\bnever\b|\bnone\b|\bcannot\b", re.IGNORECASE)
ANTONYMS = (
    ("free", "paid"), ("cheap", "expensive"), ("fast", "slow"), ("easy", "hard"),
    ("works", "broken"), ("available", "unavailable"), ("supported", "unsupported"),
    ("secure", "insecure"), ("clear", "confusing"), ("reliable", "flaky"),
)
PRICE_RE = re.compile(
    r"(?:usd|egp|eur|gbp|\$|\u20ac|\u00a3)\s*([0-9][0-9,]*(?:\.[0-9]+)?)"
    r"|([0-9][0-9,]*(?:\.[0-9]+)?)\s*(?:usd|egp|eur|gbp|dollars?|pounds?|euros?|جنيه)",
    re.IGNORECASE,
)
PERCENT_RE = re.compile(r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*(?:%|percent)", re.IGNORECASE)

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

# Words that carry no subject on their own: two claims sharing only these are not about the same thing.
GENERIC_PRICE_TOKENS = {
    "cost", "costs", "costing", "price", "prices", "priced", "pricing", "plan", "plans", "month",
    "monthly", "year", "yearly", "annual", "per", "usd", "egp", "eur", "gbp", "dollar", "dollars",
    "pound", "pounds", "euro", "euros", "free", "paid", "cheap", "expensive", "page", "review",
}


@dataclass
class Contradiction:
    a_id: str
    b_id: str
    kind: str
    severity: str
    similarity: float
    rationale: str
    preferred_id: str = ""
    preferred_reason: str = ""

    def as_dict(self) -> dict:
        return {
            "a_id": self.a_id,
            "b_id": self.b_id,
            "kind": self.kind,
            "severity": self.severity,
            "similarity": round(self.similarity, 4),
            "rationale": self.rationale,
            "preferred_id": self.preferred_id,
            "preferred_reason": self.preferred_reason,
        }


def _number(text: str) -> float | None:
    try:
        return float(text.replace(",", ""))
    except (AttributeError, ValueError):
        return None


def extract_metric_values(text: str) -> dict[str, list[float]]:
    """Numbers that look like a price or a percentage, grouped by metric name."""
    found: dict[str, list[float]] = {}
    for match in PRICE_RE.finditer(text or ""):
        value = _number(match.group(1) or match.group(2) or "")
        if value is not None:
            found.setdefault("price", []).append(value)
    for match in PERCENT_RE.finditer(text or ""):
        value = _number(match.group(1) or "")
        if value is not None:
            found.setdefault("percent", []).append(value)
    return found


def _differ(a: float, b: float, tolerance: float = 0.05) -> bool:
    scale = max(abs(a), abs(b), 1e-9)
    return abs(a - b) / scale > tolerance


def _gap_severity(a: float, b: float) -> str:
    scale = max(abs(a), abs(b), 1e-9)
    gap = abs(a - b) / scale
    if gap >= 0.5:
        return "high"
    if gap >= 0.2:
        return "medium"
    return "low"


def _negated(text: str) -> bool:
    tokens = set(tokenize(text))
    if tokens.intersection(NEGATION_CUES):
        return True
    return bool(NEGATION_RE.search(text or ""))


def _antonym_hits(a: str, b: str) -> list[tuple[str, str]]:
    ta, tb = set(tokenize(a)), set(tokenize(b))
    hits = []
    for left, right in ANTONYMS:
        if (left in ta and right in tb) or (right in ta and left in tb):
            hits.append((left, right))
    return hits


def _prefer(a: EvidenceItem, b: EvidenceItem) -> tuple[str, str]:
    """Verified beats inferred, then confidence, then the more recent retrieval."""
    rank = {"verified": 0, "inferred": 1}
    key_a = (rank.get(a.status, 1), -a.confidence, "~" + a.retrieved_at)
    key_b = (rank.get(b.status, 1), -b.confidence, "~" + b.retrieved_at)
    # ISO dates compare as strings; the "~" keeps the tuple types uniform.
    newer_is_a = a.retrieved_at > b.retrieved_at
    if key_a[0] != key_b[0]:
        winner, loser = (a, b) if key_a[0] < key_b[0] else (b, a)
        return winner.id, f"{winner.id} is {winner.status} and {loser.id} is {loser.status}"
    if abs(key_a[1] - key_b[1]) > 1e-9:
        winner, loser = (a, b) if key_a[1] < key_b[1] else (b, a)
        return winner.id, f"{winner.id} has higher confidence ({winner.confidence} vs {loser.confidence})"
    if a.retrieved_at == b.retrieved_at:
        return a.id, f"{a.id} and {b.id} match on status, confidence and date; keeping the first"
    if newer_is_a:
        return a.id, f"{a.id} was retrieved later ({a.retrieved_at} vs {b.retrieved_at})"
    return b.id, f"{b.id} was retrieved later ({b.retrieved_at} vs {a.retrieved_at})"


def _numeric_candidate_pairs(items: Sequence[EvidenceItem], index: SemanticIndex) -> list[tuple[int, int, float]]:
    """Pairs whose claims state the same metric with different numbers, even if worded differently.

    Wording similarity alone would miss "costs $9 ... on the pricing page" vs "costs $19 ... per a
    review". Two claims qualify when they share a metric, give a different single value for it, and share
    at least one token that is not a generic price word (so "Basic $9" vs "Pro $19" is not a conflict).
    """
    out: list[tuple[int, int, float]] = []
    by_metric: dict[str, list[tuple[int, dict[str, list[float]]]]] = {}
    for i, item in enumerate(items):
        values = extract_metric_values(item.claim)
        for metric in values:
            by_metric.setdefault(metric, []).append((i, values))
    for metric, group in by_metric.items():
        for (i, va), (j, vb) in combinations(group, 2):
            if len(va[metric]) != 1 or len(vb[metric]) != 1 or not _differ(va[metric][0], vb[metric][0]):
                continue
            shared = set(tokenize(items[i].claim)) & set(tokenize(items[j].claim))
            subject = {t for t in shared if t not in GENERIC_PRICE_TOKENS and not t.isdigit() and len(t) > 2}
            if not subject:
                continue
            out.append((i, j, cosine(index.vectors[i], index.vectors[j])))
    return out


def detect_contradictions(items: Sequence[EvidenceItem], backend: EmbeddingBackend | None = None,
                          similarity_threshold: float = 0.55) -> list[Contradiction]:
    """All contradictions found among ``items``, worst first."""
    items = list(items)
    if len(items) < 2:
        return []

    found: dict[tuple[str, str], Contradiction] = {}

    def record(a: EvidenceItem, b: EvidenceItem, kind: str, severity: str, similarity: float, why: str) -> None:
        key = tuple(sorted((a.id, b.id)))
        if key in found:
            return
        preferred_id, preferred_reason = _prefer(a, b)
        found[key] = Contradiction(a.id, b.id, kind, severity, similarity, why, preferred_id, preferred_reason)

    # 1. structured metric conflicts (same metric and segment, different value)
    by_metric: dict[tuple[str, str], list[EvidenceItem]] = {}
    for item in items:
        if item.metric and item.value is not None:
            by_metric.setdefault((item.metric.strip().lower(), item.segment.strip().lower()), []).append(item)
    for (metric, segment), group in by_metric.items():
        for a, b in combinations(group, 2):
            if _differ(a.value, b.value):
                where = f" for segment {segment!r}" if segment else ""
                record(a, b, "metric", _gap_severity(a.value, b.value), 1.0,
                       f"same metric {metric!r}{where}: {a.value} vs {b.value}")

    # 2. textual checks: similar claims, plus claim-text numbers about the same subject
    index = SemanticIndex([i.claim for i in items], backend=backend)
    candidate_pairs: dict[tuple[int, int], float] = {(p.a, p.b): p.score
                                                     for p in index.similar_pairs(similarity_threshold)}
    for i, j, score in _numeric_candidate_pairs(items, index):
        candidate_pairs.setdefault((i, j), score)

    class _Pair:
        __slots__ = ("a", "b", "score")

        def __init__(self, a, b, score):
            self.a, self.b, self.score = a, b, score

    ordered_pairs = [_Pair(a, b, score) for (a, b), score in
                     sorted(candidate_pairs.items(), key=lambda kv: (-kv[1], kv[0]))]
    for pair in ordered_pairs:
        a, b = items[pair.a], items[pair.b]
        key = tuple(sorted((a.id, b.id)))
        if key in found:
            continue
        va, vb = extract_metric_values(a.claim), extract_metric_values(b.claim)
        conflict = ""
        severity = "low"
        for metric in sorted(set(va) & set(vb)):
            if len(va[metric]) == 1 and len(vb[metric]) == 1 and _differ(va[metric][0], vb[metric][0]):
                conflict = f"both claims state a {metric}: {va[metric][0]} vs {vb[metric][0]}"
                severity = _gap_severity(va[metric][0], vb[metric][0])
                break
        if conflict:
            record(a, b, "numeric", severity, pair.score, conflict)
            continue
        if _negated(a.claim) != _negated(b.claim):
            shared = set(tokenize(a.claim)) & set(tokenize(b.claim)) - set(NEGATION_CUES)
            if len(shared) >= 2:
                record(a, b, "negation", "medium", pair.score,
                       f"one claim negates what the other states (shared terms: {', '.join(sorted(shared)[:4])})")
                continue
        antonyms = _antonym_hits(a.claim, b.claim)
        if antonyms:
            left, right = antonyms[0]
            record(a, b, "antonym", "medium", pair.score, f"opposite terms in similar claims: {left}/{right}")

    result = list(found.values())
    result.sort(key=lambda c: (SEVERITY_ORDER.get(c.severity, 3), -c.similarity, c.a_id, c.b_id))
    return result


def contradiction_report(items: Iterable[EvidenceItem], backend: EmbeddingBackend | None = None,
                         similarity_threshold: float = 0.55) -> dict:
    """Contradictions plus counts, ready to embed in a report."""
    items = list(items)
    found = detect_contradictions(items, backend=backend, similarity_threshold=similarity_threshold)
    by_kind: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    for c in found:
        by_kind[c.kind] = by_kind.get(c.kind, 0) + 1
        by_severity[c.severity] = by_severity.get(c.severity, 0) + 1
    return {
        "checked_items": len(items),
        "contradictions": [c.as_dict() for c in found],
        "by_kind": by_kind,
        "by_severity": by_severity,
        "needs_human_review": sum(1 for c in found if c.severity in {"high", "medium"}),
    }
