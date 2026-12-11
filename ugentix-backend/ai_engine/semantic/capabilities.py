"""Capability report: what this installation can actually do, and what degrades without it.

A research system that silently invents the missing half of its inputs is worse than one that says what
it is missing. This module answers, in one call, which external services and credentials are configured
and which packages are installed, and what specifically gets weaker when one is absent.

No secret value is ever returned or printed: a configured credential is reported as "present" with the
name of the variable that supplied it and its length, nothing more.
"""
from __future__ import annotations

import importlib.util
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Sequence

AVAILABLE = "available"
DEGRADED = "degraded"
MISSING = "missing"
NOT_CHECKED = "not_checked"


@dataclass
class Capability:
    name: str
    kind: str          # credential | package | backend | storage
    status: str
    detail: str
    degrades: str = ""
    env_vars: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {"name": self.name, "kind": self.kind, "status": self.status, "detail": self.detail,
                "degrades": self.degrades, "env_vars": list(self.env_vars)}

    def line(self) -> str:
        tag = {AVAILABLE: "OK  ", DEGRADED: "WARN", MISSING: "MISS", NOT_CHECKED: "SKIP"}.get(self.status, "????")
        text = f"{tag} {self.name}: {self.detail}"
        if self.status in {MISSING, DEGRADED} and self.degrades:
            text += f" -> {self.degrades}"
        return text


@dataclass
class CapabilityReport:
    capabilities: list[Capability]
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).replace(microsecond=0).isoformat())

    def by_name(self, name: str) -> Capability | None:
        for cap in self.capabilities:
            if cap.name == name:
                return cap
        return None

    def with_status(self, *statuses: str) -> list[Capability]:
        return [c for c in self.capabilities if c.status in statuses]

    def missing(self) -> list[Capability]:
        return self.with_status(MISSING)

    def degraded(self) -> list[Capability]:
        return self.with_status(DEGRADED)

    def summary_lines(self) -> list[str]:
        return [c.line() for c in self.capabilities]

    def degradation_notes(self) -> list[str]:
        return [f"{c.name}: {c.degrades}" for c in self.capabilities
                if c.status in {MISSING, DEGRADED} and c.degrades]

    def as_dict(self) -> dict:
        return {"generated_at": self.generated_at,
                "counts": {status: len(self.with_status(status)) for status in (AVAILABLE, DEGRADED, MISSING, NOT_CHECKED)},
                "capabilities": [c.as_dict() for c in self.capabilities],
                "degradation_notes": self.degradation_notes()}

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.as_dict(), indent=indent, ensure_ascii=False)

    def text_report(self) -> str:
        lines = [f"UGENTIX capability report ({self.generated_at})", ""]
        lines.extend(self.summary_lines())
        notes = self.degradation_notes()
        if notes:
            lines.extend(["", "What degrades without the missing pieces:"])
            lines.extend(f"- {note}" for note in notes)
        return "\n".join(lines)


def _find_spec(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _first_secret(env: dict, names: Sequence[str]) -> tuple[str, int] | None:
    for name in names:
        value = (env.get(name) or "").strip()
        if value:
            return name, len(value)
    return None


def _credential(name: str, names: Sequence[str], env: dict, degrades: str, kind: str = "credential") -> Capability:
    found = _first_secret(env, names)
    if found:
        source, length = found
        return Capability(name, kind, AVAILABLE, f"present via {source} ({length} chars)", "", tuple(names))
    return Capability(name, kind, MISSING, f"not set (checked {', '.join(names)})", degrades, tuple(names))


def _package(name: str, module: str, degrades: str, kind: str = "package") -> Capability:
    if _find_spec(module):
        return Capability(name, kind, AVAILABLE, f"{module} importable", "", ())
    return Capability(name, kind, MISSING, f"{module} not installed", degrades, ())


def capability_report(env: dict | None = None, load_embeddings: bool = False) -> CapabilityReport:
    """Report what works here. ``load_embeddings=True`` loads the model (can download ~90 MB)."""
    env = dict(os.environ if env is None else env)
    caps: list[Capability] = []

    caps.append(_credential(
        "llm_credentials",
        ("LLM_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
         "OPENROUTER_API_KEY", "GROQ_API_KEY"),
        env,
        "agents fall back to the rule-based path: no LLM reasoning and no LLM-written report",
    ))
    for name, names in (
        ("search:serpapi", ("SERPAPI_API_KEY",)),
        ("search:tavily", ("TAVILY_API_KEY",)),
        ("search:brave", ("BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY")),
        ("search:exa", ("EXA_API_KEY",)),
        ("search:google_cse", ("GOOGLE_CSE_ID",)),
        ("search:searxng", ("SEARXNG_BASE_URL",)),
    ):
        caps.append(_credential(name, names, env,
                                "market evidence must be supplied as explicit URLs instead of being discovered"))

    caps.append(_package("web_extraction", "playwright",
                         "no browser extraction: pages can be fetched but not rendered or interacted with"))
    caps.append(_package("http_client", "httpx", "falls back to urllib for plain HTTP fetching"))
    caps.append(_package("numpy", "numpy", "slower vector maths; clustering still runs on the pure-Python path"))

    from .embeddings import neural_available, sklearn_available

    neural_ok, neural_detail = neural_available()
    sklearn_ok, sklearn_detail = sklearn_available()
    if load_embeddings:
        try:
            from .embeddings import build_backend

            backend = build_backend()
            info = backend.info
            caps.append(Capability("embeddings", "backend", DEGRADED if info.degraded else AVAILABLE,
                                   info.summary(), "" if not info.degraded else
                                   "semantic similarity is lexical (word overlap) instead of meaning-based"))
        except Exception as exc:
            caps.append(Capability("embeddings", "backend", MISSING,
                                   f"no embedding backend could be built ({type(exc).__name__}: {exc})",
                                   "semantic retrieval, deduplication and clustering cannot run"))
    else:
        if neural_ok:
            caps.append(Capability("embeddings", "backend", AVAILABLE,
                                   f"neural backend expected ({neural_detail}); model not loaded in this check",
                                   "", ("UGENTIX_EMBEDDING_MODEL", "UGENTIX_EMBEDDING_BACKEND")))
        elif sklearn_ok:
            caps.append(Capability("embeddings", "backend", DEGRADED,
                                   f"TF-IDF only: {neural_detail}; {sklearn_detail}",
                                   "semantic similarity is lexical (word overlap) instead of meaning-based"))
        else:
            caps.append(Capability("embeddings", "backend", DEGRADED,
                                   f"pure-Python TF-IDF only: {neural_detail}; {sklearn_detail}",
                                   "semantic similarity is lexical and slower"))

    caps.append(_package("cluster:hdbscan", "hdbscan",
                         "clustering falls back to agglomerative, then to greedy cosine grouping"))
    caps.append(_package("cluster:sklearn", "sklearn",
                         "clustering falls back to the pure-Python greedy cosine clusterer"))
    caps.append(_package("graph:networkx", "networkx",
                         "the behaviour graph falls back to an in-repo graph implementation"))
    caps.append(_package("optimizer:ortools", "ortools",
                         "improvement selection uses the pure-Python exact/greedy baseline"))

    if (env.get("DATABASE_URL") or "").strip():
        caps.append(Capability("storage:database", "storage", AVAILABLE, "DATABASE_URL is set", "", ("DATABASE_URL",)))
    else:
        caps.append(Capability("storage:database", "storage", DEGRADED,
                               "DATABASE_URL not set; SQLite fallback", "runs are single-process and not shared"))

    return CapabilityReport(caps)
