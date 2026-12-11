"""UGENTIX semantic and evidence layer.

Public surface:

* embeddings      - one interface, neural (sentence-transformers) with a deterministic TF-IDF fallback
* similarity      - cosine search, retrieval, near-duplicate detection
* evidence        - claims with source URL, retrieval date, confidence, limitations, verified/inferred
* contradiction   - deterministic disagreement detection with a suggested winner
* segmentation    - unsupervised clustering of customer evidence into candidate segments + ICP hypotheses
* capabilities    - which services, credentials and packages are configured, and what degrades without them
"""
from .embeddings import (  # noqa: F401
    BackendInfo,
    EmbeddingBackend,
    EmbeddingNotFittedError,
    EmbeddingUnavailableError,
    PureTfidfBackend,
    SentenceTransformerBackend,
    SklearnTfidfBackend,
    build_backend,
    cosine,
    fit_backend,
    get_backend,
    neural_available,
    reset_cache,
    sklearn_available,
)
from .similarity import PairScore, SearchHit, SemanticIndex, rank_by_similarity  # noqa: F401
from .evidence import (  # noqa: F401
    STATUS_INFERRED,
    STATUS_VERIFIED,
    EvidenceError,
    EvidenceItem,
    EvidenceStore,
)
from .contradiction import Contradiction, contradiction_report, detect_contradictions  # noqa: F401
from .segmentation import Segment, SegmentationResult, segment_texts  # noqa: F401
from .capabilities import Capability, CapabilityReport, capability_report  # noqa: F401

__all__ = [
    "BackendInfo", "EmbeddingBackend", "EmbeddingNotFittedError", "EmbeddingUnavailableError",
    "PureTfidfBackend", "SentenceTransformerBackend", "SklearnTfidfBackend", "build_backend", "cosine",
    "fit_backend", "get_backend", "neural_available", "reset_cache", "sklearn_available",
    "PairScore", "SearchHit", "SemanticIndex", "rank_by_similarity",
    "STATUS_INFERRED", "STATUS_VERIFIED", "EvidenceError", "EvidenceItem", "EvidenceStore",
    "Contradiction", "contradiction_report", "detect_contradictions",
    "Segment", "SegmentationResult", "segment_texts",
    "Capability", "CapabilityReport", "capability_report",
]
