"""Evidence store: every claim carries where it came from and how far it can be trusted.

The rule this module enforces is simple and it is the point of the whole layer: a claim that a report
will show to a founder must have a source URL, a retrieval date, a confidence and its limitations, and
it must say whether it was verified at the source or inferred by the system. An inferred claim is
refused unless it lists at least one limitation, because "inferred with no stated limits" is how
plausible-but-wrong market claims get into a report.

Nothing here invents evidence. The store only holds what a caller added, and every read can be traced
back to the item's id, URL and retrieval date.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Iterable, Sequence
from urllib.parse import urlparse

from .embeddings import EmbeddingBackend
from .similarity import SearchHit, SemanticIndex

STATUS_VERIFIED = "verified"
STATUS_INFERRED = "inferred"
STATUSES = (STATUS_VERIFIED, STATUS_INFERRED)
SOURCE_TYPES = ("web", "review", "pricing_page", "survey", "interview", "internal", "social")


class EvidenceError(ValueError):
    """An evidence item is not usable as evidence (missing source, bad confidence, no limits...)."""


def _parse_retrieved_at(value: str) -> str:
    text = (value or "").strip()
    if not text:
        raise EvidenceError("retrieved_at is required (the date the source was read, ISO 8601)")
    candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        try:
            parsed = datetime.combine(date.fromisoformat(text), datetime.min.time())
        except ValueError as exc:
            raise EvidenceError(f"retrieved_at is not an ISO 8601 date or datetime: {text!r}") from exc
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed.isoformat(timespec="seconds") if (parsed.hour or parsed.minute or parsed.second) else parsed.date().isoformat()


def _check_url(value: str) -> str:
    text = (value or "").strip()
    if not text:
        raise EvidenceError("source_url is required: evidence without a source is not evidence")
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https"):
        raise EvidenceError(f"source_url must be an http(s) URL, got {text!r}")
    host = parsed.netloc.split("@")[-1].split(":")[0].lower()
    if not host:
        raise EvidenceError(f"source_url has no host: {text!r}")
    if "." not in host and host not in {"localhost"}:
        raise EvidenceError(f"source_url host looks wrong: {text!r}")
    return text


@dataclass
class EvidenceItem:
    """One claim with its provenance. Construct with keywords; validation happens immediately."""

    claim: str
    source_url: str
    retrieved_at: str
    confidence: float = 0.5
    limitations: list[str] = field(default_factory=list)
    status: str = STATUS_INFERRED
    quote: str = ""
    publisher: str = ""
    source_type: str = "web"
    segment: str = ""
    metric: str = ""
    value: float | None = None
    tags: list[str] = field(default_factory=list)
    id: str = ""

    def __post_init__(self) -> None:
        self.claim = (self.claim or "").strip()
        if not self.claim:
            raise EvidenceError("claim is required")
        self.source_url = _check_url(self.source_url)
        self.retrieved_at = _parse_retrieved_at(self.retrieved_at)
        if isinstance(self.confidence, bool) or not isinstance(self.confidence, (int, float)):
            raise EvidenceError(f"confidence must be a number between 0 and 1, got {self.confidence!r}")
        self.confidence = float(self.confidence)
        if not 0.0 <= self.confidence <= 1.0:
            raise EvidenceError(f"confidence must be between 0 and 1, got {self.confidence}")
        self.status = (self.status or "").strip().lower()
        if self.status not in STATUSES:
            raise EvidenceError(f"status must be one of {STATUSES}, got {self.status!r}")
        self.limitations = [str(x).strip() for x in (self.limitations or []) if str(x).strip()]
        if self.status == STATUS_INFERRED and not self.limitations:
            raise EvidenceError("an inferred claim must record at least one limitation")
        if self.source_type not in SOURCE_TYPES:
            raise EvidenceError(f"source_type must be one of {SOURCE_TYPES}, got {self.source_type!r}")
        if self.value is not None:
            try:
                self.value = float(self.value)
            except (TypeError, ValueError) as exc:
                raise EvidenceError(f"value must be numeric when set, got {self.value!r}") from exc
        self.tags = [str(t) for t in (self.tags or [])]
        if not self.id:
            digest = hashlib.sha1(f"{self.claim}|{self.source_url}|{self.retrieved_at}".encode("utf-8"))
            self.id = f"ev-{digest.hexdigest()[:12]}"

    @property
    def verified(self) -> bool:
        return self.status == STATUS_VERIFIED

    def is_stale(self, max_age_days: int = 180, today: date | None = None) -> bool:
        """Whether the source was read longer ago than ``max_age_days`` (calendar days)."""
        today = today or date.today()
        try:
            then = date.fromisoformat(self.retrieved_at[:10])
        except ValueError:
            return True
        return (today - then).days > max_age_days

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "claim": self.claim,
            "source_url": self.source_url,
            "retrieved_at": self.retrieved_at,
            "confidence": self.confidence,
            "limitations": list(self.limitations),
            "status": self.status,
            "quote": self.quote,
            "publisher": self.publisher,
            "source_type": self.source_type,
            "segment": self.segment,
            "metric": self.metric,
            "value": self.value,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EvidenceItem":
        allowed = {f for f in cls.__dataclass_fields__ if f != "id"}
        payload = {k: v for k, v in (data or {}).items() if k in allowed}
        if "id" in (data or {}) and data["id"]:
            payload["id"] = data["id"]
        return cls(**payload)


class EvidenceStore:
    """An ordered, de-duplicated collection of :class:`EvidenceItem`."""

    def __init__(self, items: Iterable[EvidenceItem] | None = None):
        self._items: dict[str, EvidenceItem] = {}
        self.duplicates_skipped = 0
        if items:
            self.add_many(items)

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self):
        return iter(self._items.values())

    def __contains__(self, item_id: str) -> bool:
        return item_id in self._items

    def add(self, item: EvidenceItem) -> str:
        if not isinstance(item, EvidenceItem):
            raise EvidenceError("EvidenceStore.add expects an EvidenceItem")
        if item.id in self._items:
            self.duplicates_skipped += 1
            return item.id
        self._items[item.id] = item
        return item.id

    def add_many(self, items: Iterable[EvidenceItem]) -> list[str]:
        return [self.add(item) for item in items]

    def get(self, item_id: str) -> EvidenceItem | None:
        return self._items.get(item_id)

    def all(self) -> list[EvidenceItem]:
        return list(self._items.values())

    def filter(self, status: str | None = None, segment: str | None = None,
               source_type: str | None = None, tag: str | None = None) -> list[EvidenceItem]:
        out = []
        for item in self._items.values():
            if status and item.status != status:
                continue
            if segment and item.segment != segment:
                continue
            if source_type and item.source_type != source_type:
                continue
            if tag and tag not in item.tags:
                continue
            out.append(item)
        return out

    def sources(self) -> list[str]:
        seen: list[str] = []
        for item in self._items.values():
            if item.source_url not in seen:
                seen.append(item.source_url)
        return seen

    def index(self, backend: EmbeddingBackend | None = None) -> SemanticIndex:
        items = self.all()
        return SemanticIndex(
            [i.claim for i in items],
            backend=backend,
            metadata=[{"id": i.id, "status": i.status, "source_url": i.source_url} for i in items],
        )

    def search(self, query: str, k: int = 5, backend: EmbeddingBackend | None = None) -> list[SearchHit]:
        if not self._items:
            return []
        return self.index(backend=backend).search(query, k=k)

    def stats(self, stale_after_days: int = 180) -> dict:
        items = self.all()
        total = len(items)
        verified = sum(1 for i in items if i.verified)
        confidences = [i.confidence for i in items]
        return {
            "total": total,
            "verified": verified,
            "inferred": total - verified,
            "verified_share": round(verified / total, 3) if total else 0.0,
            "sources": len(self.sources()),
            "segments": sorted({i.segment for i in items if i.segment}),
            "avg_confidence": round(sum(confidences) / total, 3) if total else 0.0,
            "stale": sum(1 for i in items if i.is_stale(stale_after_days)),
            "duplicates_skipped": self.duplicates_skipped,
        }

    def merge(self, other: "EvidenceStore") -> "EvidenceStore":
        self.add_many(other.all())
        return self

    def to_json(self, indent: int = 2) -> str:
        return json.dumps({"items": [i.as_dict() for i in self.all()]}, indent=indent, ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str) -> "EvidenceStore":
        payload = json.loads(text or "{}")
        rows = payload.get("items", []) if isinstance(payload, dict) else payload
        return cls(EvidenceItem.from_dict(row) for row in rows)

    def as_dict(self) -> dict:
        return {"items": [i.as_dict() for i in self.all()], "stats": self.stats()}
