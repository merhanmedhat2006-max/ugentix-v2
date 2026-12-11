"""Embedding backends for the UGENTIX semantic layer.

One small interface, two real implementations, chosen at runtime and reported honestly:

* ``sentence-transformers`` (neural, preferred): loads a real pre-trained sentence-embedding model and
  runs inference only. Nothing is trained or fine-tuned here.
* ``tfidf`` (lexical, fallback): deterministic TF-IDF vectors, using scikit-learn when it is installed
  and an in-repo pure-Python TF-IDF when it is not.

There are no random vectors and no placeholder vectors. If neither backend can be built the factory
raises :class:`EmbeddingUnavailableError` instead of returning something that pretends to work. When the
neural backend is requested but cannot be loaded, the factory falls back and says exactly why in
``backend.info.reason``, so a report can state which backend produced a number.

Environment variables
---------------------
UGENTIX_EMBEDDING_BACKEND   auto (default) | neural | tfidf
                            auto   = sentence-transformers if it imports and its model loads, else TF-IDF
                            neural = same, but the fallback reason says it was explicitly requested
                            tfidf  = never try to load a neural model (fast, no download)
UGENTIX_EMBEDDING_MODEL     sentence-transformers model name
                            (default: sentence-transformers/all-MiniLM-L6-v2, 384 dims, ~90 MB.
                            Set BAAI/bge-m3 for the multilingual model named in the spec: ~2.2 GB.)
UGENTIX_EMBEDDING_DEVICE    cpu (default) | cuda | mps
UGENTIX_EMBEDDING_BATCH     neural batch size (default 32)
UGENTIX_EMBEDDING_MAX_SEQ   neural max sequence length (default 256)
UGENTIX_EMBEDDING_OFFLINE   1 = never download a model (also honors HF_HUB_OFFLINE)

Everything here is read-only inference. No API key is needed and none is printed.
"""
from __future__ import annotations

import logging
import math
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable, Sequence

LOG = logging.getLogger("ugentix.semantic")

NEURAL = "neural"
LEXICAL = "lexical"

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
ENV_BACKEND = "UGENTIX_EMBEDDING_BACKEND"
ENV_MODEL = "UGENTIX_EMBEDDING_MODEL"
ENV_DEVICE = "UGENTIX_EMBEDDING_DEVICE"
ENV_BATCH = "UGENTIX_EMBEDDING_BATCH"
ENV_MAX_SEQ = "UGENTIX_EMBEDDING_MAX_SEQ"
ENV_OFFLINE = "UGENTIX_EMBEDDING_OFFLINE"

TOKEN_PATTERN = r"(?u)\b\w\w+\b"


class EmbeddingUnavailableError(RuntimeError):
    """No embedding backend could be built. Callers must degrade, not invent vectors."""


class EmbeddingNotFittedError(RuntimeError):
    """A lexical backend was asked to encode before it was fitted on a corpus."""


def _flag(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _l2(vec: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(float(x) * float(x) for x in vec))
    if norm <= 0.0:
        return [0.0 for _ in vec]
    return [float(x) / norm for x in vec]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine similarity of two vectors. A zero vector has no direction, so it scores 0.0."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(float(x) * float(y) for x, y in zip(a, b))
    na = math.sqrt(sum(float(x) * float(x) for x in a))
    nb = math.sqrt(sum(float(y) * float(y) for y in b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def _clean_corpus(corpus: Iterable[str]) -> list[str]:
    texts = [("" if t is None else str(t)) for t in corpus]
    if not texts:
        raise ValueError("corpus is empty: a lexical backend needs at least one document to fit")
    if not any(t.strip() for t in texts):
        raise ValueError("corpus has no usable text")
    return texts


def tokenize(text: str) -> list[str]:
    """Lowercased word tokens of two or more characters (Unicode-aware: Arabic works)."""
    return re.findall(TOKEN_PATTERN, (" " + (text or "").lower() + " "))


@dataclass(frozen=True)
class BackendInfo:
    """What a backend actually is, so a report can name it instead of guessing."""

    name: str
    kind: str
    model: str
    dimension: int
    deterministic: bool
    degraded: bool
    reason: str

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "model": self.model,
            "dimension": self.dimension,
            "deterministic": self.deterministic,
            "degraded": self.degraded,
            "reason": self.reason,
        }

    def summary(self) -> str:
        state = "fallback" if self.degraded else "preferred"
        return f"{self.name} ({self.kind}, {self.dimension} dims, {state}): {self.reason}"


class EmbeddingBackend(ABC):
    """The one interface the rest of the semantic layer uses."""

    @property
    @abstractmethod
    def info(self) -> BackendInfo:
        ...

    @property
    @abstractmethod
    def fitted(self) -> bool:
        ...

    @abstractmethod
    def fit(self, corpus: Sequence[str]) -> "EmbeddingBackend":
        ...

    @abstractmethod
    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        ...

    def encode_one(self, text: str) -> list[float]:
        return self.encode([text])[0]

    def similarity(self, a: str, b: str) -> float:
        va, vb = self.encode([a, b])
        return cosine(va, vb)

    def describe(self) -> str:
        return self.info.summary()


def load_sentence_transformer(model_name: str, device: str = "cpu", offline: bool = False):
    """Load a pre-trained sentence-transformers model for inference. Imported lazily."""
    if offline:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from sentence_transformers import SentenceTransformer  # lazy: optional dependency

    return SentenceTransformer(model_name, device=device)


def neural_available() -> tuple[bool, str]:
    """Whether the neural backend can be imported at all, without downloading a model."""
    try:
        import sentence_transformers  # noqa: F401
    except Exception as exc:  # ImportError, or a broken torch build
        return False, f"sentence-transformers not importable: {type(exc).__name__}: {exc}"
    return True, "sentence-transformers importable"


def sklearn_available() -> tuple[bool, str]:
    try:
        import sklearn  # noqa: F401
        from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: F401
    except Exception as exc:
        return False, f"scikit-learn not importable: {type(exc).__name__}: {exc}"
    return True, "scikit-learn importable"


class SentenceTransformerBackend(EmbeddingBackend):
    """Pre-trained neural sentence embeddings, inference only."""

    def __init__(self, model_name: str | None = None, device: str | None = None,
                 batch_size: int | None = None, max_seq_length: int | None = None,
                 offline: bool | None = None):
        self.model_name = model_name or os.environ.get(ENV_MODEL) or DEFAULT_MODEL
        self.device = device or os.environ.get(ENV_DEVICE) or "cpu"
        self.batch_size = int(batch_size or os.environ.get(ENV_BATCH) or 32)
        self.max_seq_length = int(max_seq_length or os.environ.get(ENV_MAX_SEQ) or 256)
        self.offline = _flag(offline if offline is not None else os.environ.get(ENV_OFFLINE))
        self._model = load_sentence_transformer(self.model_name, self.device, self.offline)
        try:
            self._model.max_seq_length = self.max_seq_length
        except Exception:  # a model that refuses the setting still encodes
            pass
        get_dim = getattr(self._model, "get_embedding_dimension", None) or \
            self._model.get_sentence_embedding_dimension
        self._dim = int(get_dim())
        self._info = BackendInfo(
            name="sentence-transformers",
            kind=NEURAL,
            model=self.model_name,
            dimension=self._dim,
            deterministic=True,
            degraded=False,
            reason=f"pre-trained model {self.model_name} loaded on {self.device}; inference only, no training",
        )

    @property
    def info(self) -> BackendInfo:
        return self._info

    @property
    def fitted(self) -> bool:
        return True  # a pre-trained model needs no fitting on the local corpus

    def fit(self, corpus: Sequence[str] | None = None) -> "SentenceTransformerBackend":
        return self  # nothing to learn; kept so both backends share one interface

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        items = [("" if t is None else str(t)) for t in texts]
        if not items:
            return []
        vectors = self._model.encode(
            items,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [[float(x) for x in row] for row in vectors]


class _TfidfBase(EmbeddingBackend):
    """Shared bookkeeping for the two deterministic lexical backends."""

    name = "tfidf"
    how = ""

    def __init__(self, reason: str = ""):
        self._fitted = False
        self._dim = 0
        self._reason = reason

    @property
    def fitted(self) -> bool:
        return self._fitted

    @property
    def info(self) -> BackendInfo:
        return BackendInfo(
            name=self.name,
            kind=LEXICAL,
            model=f"tf-idf (1-2 grams, sublinear tf){self.how}",
            dimension=self._dim,
            deterministic=True,
            degraded=True,
            reason=self._reason or "lexical fallback: matches words, not meaning",
        )

    def _require_fitted(self) -> None:
        if not self._fitted:
            raise EmbeddingNotFittedError(
                "this TF-IDF backend has to be fitted on a corpus first: call fit(texts) "
                "or use fit_backend(texts) / SemanticIndex(...)"
            )


class SklearnTfidfBackend(_TfidfBase):
    """Deterministic TF-IDF vectors from scikit-learn."""

    name = "tfidf-sklearn"
    how = " via scikit-learn"

    def __init__(self, reason: str = ""):
        super().__init__(reason=reason)
        self._vectorizer = None

    def fit(self, corpus: Sequence[str]) -> "SklearnTfidfBackend":
        texts = _clean_corpus(corpus)
        from sklearn.feature_extraction.text import TfidfVectorizer

        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            min_df=1,
            lowercase=True,
            strip_accents="unicode",
            token_pattern=TOKEN_PATTERN,
            norm="l2",
        )
        try:
            vectorizer.fit(texts)
        except ValueError:  # empty vocabulary (e.g. every document was punctuation)
            self._vectorizer = None
            self._fitted = True
            self._dim = 0
            return self
        self._vectorizer = vectorizer
        self._dim = len(vectorizer.vocabulary_)
        self._fitted = True
        return self

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        self._require_fitted()
        items = [("" if t is None else str(t)) for t in texts]
        if not items:
            return []
        if self._vectorizer is None:
            return [[0.0] * max(1, self._dim) for _ in items]
        matrix = self._vectorizer.transform(items).toarray()
        return [[float(x) for x in row] for row in matrix]


class PureTfidfBackend(_TfidfBase):
    """Deterministic TF-IDF in plain Python, for installations without scikit-learn."""

    name = "tfidf-pure"
    how = " in pure Python"

    def __init__(self, reason: str = ""):
        super().__init__(reason=reason)
        self._vocab: list[str] = []
        self._index: dict[str, int] = {}
        self._idf: list[float] = []

    def fit(self, corpus: Sequence[str]) -> "PureTfidfBackend":
        texts = _clean_corpus(corpus)
        docs = [tokenize(t) for t in texts]
        df: dict[str, int] = {}
        for tokens in docs:
            for term in set(tokens):
                df[term] = df.get(term, 0) + 1
        n = len(docs)
        self._vocab = sorted(df)
        self._index = {term: i for i, term in enumerate(self._vocab)}
        self._idf = [math.log((1.0 + n) / (1.0 + df[term])) + 1.0 for term in self._vocab]
        self._dim = len(self._vocab)
        self._fitted = True
        return self

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        self._require_fitted()
        items = [("" if t is None else str(t)) for t in texts]
        out: list[list[float]] = []
        for text in items:
            counts: dict[str, int] = {}
            for term in tokenize(text):
                if term in self._index:
                    counts[term] = counts.get(term, 0) + 1
            vec = [0.0] * self._dim
            for term, count in counts.items():
                i = self._index[term]
                vec[i] = (1.0 + math.log(count)) * self._idf[i]
            out.append(_l2(vec))
        return out


_NEURAL_CACHE: dict[tuple, EmbeddingBackend] = {}


def reset_cache() -> None:
    """Forget loaded models (tests and long-running workers that switch models)."""
    _NEURAL_CACHE.clear()


def build_backend(prefer: str | None = None, model: str | None = None, device: str | None = None,
                  corpus: Sequence[str] | None = None, offline: bool | None = None) -> EmbeddingBackend:
    """Build the best backend that actually works here, and record why it is the one chosen."""
    choice = (prefer or os.environ.get(ENV_BACKEND) or "auto").strip().lower()
    if choice not in {"auto", "neural", "sentence-transformers", "st", "tfidf", "lexical"}:
        raise ValueError(f"unknown embedding backend {choice!r}: use auto, neural or tfidf")
    neural_reason = ""

    if choice in {"auto", "neural", "sentence-transformers", "st"}:
        model_name = model or os.environ.get(ENV_MODEL) or DEFAULT_MODEL
        dev = device or os.environ.get(ENV_DEVICE) or "cpu"
        off = _flag(offline if offline is not None else os.environ.get(ENV_OFFLINE))
        key = (model_name, dev, off)
        try:
            backend = _NEURAL_CACHE.get(key)
            if backend is None:
                backend = SentenceTransformerBackend(model_name=model_name, device=dev, offline=off)
                _NEURAL_CACHE[key] = backend
            if corpus is not None:
                backend.fit(corpus)
            LOG.info("UGENTIX semantic layer: %s", backend.info.summary())
            return backend
        except Exception as exc:
            neural_reason = f"sentence-transformers backend unusable ({type(exc).__name__}: {exc})"
            if choice != "auto":
                neural_reason += f"; {choice} was requested explicitly, so the run degraded instead of failing"
            LOG.warning("UGENTIX semantic layer: %s", neural_reason)

    ok_sklearn, sklearn_detail = sklearn_available()
    if ok_sklearn:
        reason = neural_reason or "neural embeddings not requested (UGENTIX_EMBEDDING_BACKEND=tfidf)"
        backend = SklearnTfidfBackend(reason=f"{reason}; using scikit-learn TF-IDF")
    else:
        reason = neural_reason or "neural embeddings not requested"
        backend = PureTfidfBackend(
            reason=f"{reason}; scikit-learn unavailable ({sklearn_detail}); using in-repo pure-Python TF-IDF"
        )
    if corpus is not None:
        backend.fit(corpus)
    LOG.info("UGENTIX semantic layer: %s", backend.info.summary())
    return backend


def get_backend(prefer: str | None = None, model: str | None = None, device: str | None = None) -> EmbeddingBackend:
    """A backend that is ready to use; lexical backends still need ``fit(corpus)``."""
    return build_backend(prefer=prefer, model=model, device=device)


def fit_backend(corpus: Sequence[str], prefer: str | None = None, model: str | None = None,
                device: str | None = None) -> EmbeddingBackend:
    """A backend fitted on this corpus (a no-op for the neural backend)."""
    return build_backend(prefer=prefer, model=model, device=device, corpus=corpus)
