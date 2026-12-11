"""Run checkpoints: everything a run must not lose when the model provider changes or the process stops.

A provider switch is only safe if the work survives it. This module is the durable half of that promise: one JSON
document per run that holds

    plan                the task and the execution plan (goals, settings, the ordered agent list, next index)
    completed_agents    which agents already finished, so a resume does not repeat their browser work
    agent_memory        what each agent saw (visited pages, checks, step counts)
    persona_state       each agent's cognitive state (beliefs, weights, surrender status)
    conversation        the context handed between steps, bounded
    browser             the page the run stopped on and the path to the saved storage state
    behaviour_graph     the graph built so far, as a plain dict
    knowledge_graph     the semantic/evidence graph facts collected so far
    evidence            collected evidence ids/urls with their retrieval times
    market              market-research results, citations included
    steps               the completed testing steps, bounded
    provider            which provider was active and why it changed

Writes are atomic (temporary file in the same directory, then ``os.replace``), so a crash mid-save cannot leave a
half-written checkpoint that a resume would read as truth. Loading is tolerant: an unreadable or newer-version
file returns ``None`` and the run starts fresh instead of guessing.
"""
from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("ugentix.checkpoint")

VERSION = 1
SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")


def _iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class RunCheckpoint:
    """One run's durable state. Every field is plain JSON: no objects, no keys, no credentials."""

    run_id: str
    version: int = VERSION
    created_at: str = ""
    updated_at: str = ""
    target_url: str = ""
    plan: dict = field(default_factory=dict)
    completed_agents: list[str] = field(default_factory=list)
    agent_memory: dict = field(default_factory=dict)
    persona_state: dict = field(default_factory=dict)
    conversation: list = field(default_factory=list)
    browser: dict = field(default_factory=dict)
    behaviour_graph: dict = field(default_factory=dict)
    knowledge_graph: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    market: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)
    provider: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)
    resume_count: int = 0

    #: The fields a resume actually depends on; a checkpoint missing any of them is not usable.
    REQUIRED = ("run_id", "target_url")

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = _iso()
        self.updated_at = _iso()

    # --- mutating helpers -------------------------------------------------------------------------------
    def complete_agent(self, agent_id: str, memory: dict | None = None, persona: dict | None = None,
                       notes: list[str] | None = None) -> None:
        if agent_id and agent_id not in self.completed_agents:
            self.completed_agents.append(agent_id)
        if memory is not None:
            self.agent_memory[agent_id] = memory
        if persona is not None:
            self.persona_state[agent_id] = persona
        for note in notes or []:
            if note and note not in self.notes:
                self.notes.append(note)
        self.updated_at = _iso()

    def say(self, role: str, text: str, limit: int = 40) -> None:
        """Record one line of the context that has to survive a switch. Bounded: the last ``limit`` lines."""
        text = " ".join(str(text or "").split())
        if not text:
            return
        self.conversation.append({"role": str(role)[:20], "text": text[:500], "at": _iso()})
        if len(self.conversation) > limit:
            del self.conversation[:-limit]
        self.updated_at = _iso()

    def record_steps(self, steps: list[dict], limit: int = 200) -> None:
        self.steps = list(steps)[-limit:]
        self.updated_at = _iso()

    def next_agents(self, ordered: list[str]) -> list[str]:
        """The agents still to run, in order. Completed ones are skipped, never repeated."""
        done = set(self.completed_agents)
        return [agent_id for agent_id in ordered if agent_id not in done]

    def usable_for(self, target_url: str) -> bool:
        return bool(self.run_id) and (not self.target_url or self.target_url == target_url) and \
            all(getattr(self, name, None) for name in self.REQUIRED)

    # --- serialization ----------------------------------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "RunCheckpoint | None":
        if not isinstance(data, dict):
            return None
        version = data.get("version")
        if isinstance(version, int) and version > VERSION:
            log.warning("checkpoint version %s is newer than this build (%s); ignoring it", version, VERSION)
            return None
        known = {f for f in cls.__dataclass_fields__}
        payload = {k: v for k, v in data.items() if k in known}
        for name in ("plan", "agent_memory", "persona_state", "browser", "behaviour_graph", "knowledge_graph",
                     "evidence", "market", "provider"):
            if not isinstance(payload.get(name), dict):
                payload[name] = {}
        for name in ("completed_agents", "conversation", "steps", "notes"):
            if not isinstance(payload.get(name), list):
                payload[name] = []
        try:
            checkpoint = cls(**payload)
        except TypeError as exc:
            log.warning("checkpoint could not be rebuilt (%s); ignoring it", exc)
            return None
        return checkpoint if checkpoint.usable_for(checkpoint.target_url) else None

    def summary(self) -> dict:
        """A small view for the report and the dashboard: no step bodies, no page lists."""
        return {"run_id": self.run_id, "version": self.version, "updated_at": self.updated_at,
                "target_url": self.target_url, "completed_agents": list(self.completed_agents),
                "agents_with_persona_state": len(self.persona_state), "steps_recorded": len(self.steps),
                "has_browser_state": bool(self.browser.get("storage_state")),
                "behaviour_graph_nodes": len((self.behaviour_graph or {}).get("nodes") or []),
                "evidence_sources": len((self.evidence or {}).get("sources") or []),
                "resume_count": self.resume_count,
                "provider": {k: self.provider.get(k) for k in ("primary", "fallback", "active_provider",
                                                              "active_model", "degraded") if k in (self.provider or {})}}


class CheckpointStore:
    """A directory of checkpoints. ``UGENTIX_CHECKPOINT_DIR`` overrides the default location."""

    def __init__(self, directory: str | os.PathLike | None = None):
        self.directory = Path(directory or os.environ.get("UGENTIX_CHECKPOINT_DIR") or ".ugentix-checkpoints")

    def path_for(self, run_id: str) -> Path:
        safe = SAFE_ID.sub("_", str(run_id or "").strip())[:80] or "run"
        return self.directory / f"{safe}.json"

    def storage_state_path(self, run_id: str) -> Path:
        safe = SAFE_ID.sub("_", str(run_id or "").strip())[:80] or "run"
        return self.directory / f"{safe}.storage.json"

    def save(self, checkpoint: RunCheckpoint) -> Path:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.path_for(checkpoint.run_id)
        payload = json.dumps(checkpoint.to_dict(), ensure_ascii=False, indent=1, default=str)
        handle, temporary = tempfile.mkstemp(dir=str(self.directory), prefix=".ckpt-", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
        return path

    def load(self, run_id: str) -> RunCheckpoint | None:
        path = self.path_for(run_id)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            log.warning("checkpoint %s is unreadable (%s); starting a fresh run", path, exc)
            return None
        return RunCheckpoint.from_dict(data)

    def delete(self, run_id: str) -> bool:
        removed = False
        for path in (self.path_for(run_id), self.storage_state_path(run_id)):
            try:
                path.unlink()
                removed = True
            except FileNotFoundError:
                continue
            except OSError as exc:
                log.warning("could not remove %s: %s", path, exc)
        return removed

    def list_ids(self) -> list[str]:
        if not self.directory.is_dir():
            return []
        return sorted(p.stem for p in self.directory.glob("*.json") if not p.stem.startswith("."))
