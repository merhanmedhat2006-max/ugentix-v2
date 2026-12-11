"""A virtual user as data: weights, a surrender threshold, beliefs with confidence, prior experience.

The point of this module is that a persona is a *structure* the code can compute with, not a paragraph an LLM is
asked to imitate. Everything the engine needs is validated on load: a typo in a weight name or a belief prior of
0.0 stops the run at startup instead of quietly changing a result.

Files live in ``personas/*.json`` and must satisfy ``persona.schema.json``. The validator here is deliberately
hand-written: the AI engine ships with no dependencies beyond the standard library, so a JSON Schema library is not
available at runtime. ``tests/test_cognitive.py`` checks the schema file and this validator agree.
"""
import json
import os
import re
from dataclasses import dataclass, field

from .features import FEATURES

PERSONA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "personas")
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "persona.schema.json")

# The four agent types the engine already runs (kept here so this package imports nothing from the engine).
KNOWN_AGENT_TYPES = ("ExplorerAgent", "GoalOrientedAgent", "FrustratedAgent", "AccessibilityAgent")

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")

TOP_LEVEL_KEYS = ("id", "name", "name_ar", "description", "goal", "agent_type", "weights", "surrender_threshold",
                  "beliefs", "prior_experiences", "belief_shifts", "belief_gain", "decay")
BELIEF_KEYS = ("name", "prior", "confidence", "label", "label_ar")
EXPERIENCE_KEYS = ("belief", "outcome", "weight", "note")


class PersonaError(ValueError):
    """Raised when a persona file cannot be used. The message lists every problem found, not just the first."""


@dataclass(frozen=True)
class BeliefSpec:
    """A belief a persona starts with: a probability and how strongly that prior holds."""
    name: str
    prior: float = 0.5
    confidence: float = 0.5
    label: str = ""
    label_ar: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "prior": self.prior, "confidence": self.confidence,
                "label": self.label, "label_ar": self.label_ar}


@dataclass(frozen=True)
class PriorExperience:
    """Something that already happened to this persona: evidence that counts before the session starts."""
    belief: str
    outcome: float = 1.0        # 1.0 = the belief held, 0.0 = it did not
    weight: float = 1.0
    note: str = ""

    def to_dict(self) -> dict:
        return {"belief": self.belief, "outcome": self.outcome, "weight": self.weight, "note": self.note}


@dataclass(frozen=True)
class Persona:
    """One virtual user. Immutable: the run's mutable state lives in ``beliefs.BeliefState``."""
    id: str
    name: str
    description: str = ""
    name_ar: str = ""
    goal: str = ""
    agent_type: str = ""
    weights: dict = field(default_factory=dict)                 # normalized to sum 1 on construction
    surrender_threshold: float = 0.35
    beliefs: tuple = ()
    prior_experiences: tuple = ()
    belief_shifts: dict = field(default_factory=dict)           # {belief: {feature: delta}}
    belief_gain: float = 1.0
    decay: float = 0.75

    # --- weights ---
    def weight(self, feature: str) -> float:
        return float(self.weights.get(feature, 0.0))

    def top_features(self, n: int = 2) -> list:
        return sorted(FEATURES, key=lambda f: (-self.weight(f), FEATURES.index(f)))[:n]

    # --- beliefs ---
    def belief(self, name: str) -> BeliefSpec | None:
        return next((b for b in self.beliefs if b.name == name), None)

    def belief_names(self) -> tuple:
        return tuple(b.name for b in self.beliefs)

    # --- bridges to the current engine ---
    def prompt_fragment(self) -> str:
        """The same persona as one sentence, for the prompt layer this package will replace."""
        cares = ", ".join(f"{f} {self.weight(f):.2f}" for f in self.top_features(2))
        return (f"{self.name}. {self.description} "
                f"What matters most: {cares}. Abandons the flow when the best available option is worth less "
                f"than {self.surrender_threshold:.2f} to them.").strip()

    def to_agent_settings(self) -> dict:
        """Keys the frontend already sends (``persona_name`` / ``persona_description``), plus the persona id."""
        return {"persona_id": self.id, "persona_name": self.name, "persona_description": self.prompt_fragment()}

    # --- serialization ---
    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "name_ar": self.name_ar, "description": self.description,
            "goal": self.goal, "agent_type": self.agent_type, "weights": dict(self.weights),
            "surrender_threshold": self.surrender_threshold,
            "beliefs": [b.to_dict() for b in self.beliefs],
            "prior_experiences": [e.to_dict() for e in self.prior_experiences],
            "belief_shifts": {k: dict(v) for k, v in self.belief_shifts.items()},
            "belief_gain": self.belief_gain, "decay": self.decay,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Persona":
        errors = validate_persona(data)
        if errors:
            raise PersonaError("invalid persona %r:\n  - %s" % (data.get("id", "?"), "\n  - ".join(errors)))
        weights = normalize(data["weights"])
        return cls(
            id=data["id"], name=data["name"], description=data.get("description", ""),
            name_ar=data.get("name_ar", ""), goal=data.get("goal", ""), agent_type=data.get("agent_type", ""),
            weights=weights, surrender_threshold=float(data.get("surrender_threshold", 0.35)),
            beliefs=tuple(BeliefSpec(name=b["name"], prior=float(b.get("prior", 0.5)),
                                     confidence=float(b.get("confidence", 0.5)),
                                     label=b.get("label", ""), label_ar=b.get("label_ar", ""))
                          for b in data.get("beliefs", [])),
            prior_experiences=tuple(PriorExperience(belief=e["belief"], outcome=float(e.get("outcome", 1.0)),
                                                    weight=float(e.get("weight", 1.0)), note=e.get("note", ""))
                                    for e in data.get("prior_experiences", [])),
            belief_shifts={k: dict(v) for k, v in (data.get("belief_shifts") or {}).items()},
            belief_gain=float(data.get("belief_gain", 1.0)),
            decay=float(data.get("decay", 0.75)),
        )


def normalize(weights: dict) -> dict:
    """Scale weights to sum to 1, keeping every feature present (missing ones become 0.0)."""
    out = {f: max(0.0, float(weights.get(f, 0.0) or 0.0)) for f in FEATURES}
    total = sum(out.values())
    if total <= 0:
        raise PersonaError("weights must have at least one positive value")
    if abs(total - 1.0) < 1e-12:
        return out          # already normalized: dividing again would only add float noise
    return {f: v / total for f, v in out.items()}


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def validate_persona(data) -> list:
    """Return a list of human-readable problems. Empty list means the persona is usable."""
    errors: list = []
    if not isinstance(data, dict):
        return ["persona must be a JSON object"]

    unknown = sorted(set(data) - set(TOP_LEVEL_KEYS))
    if unknown:
        errors.append(f"unknown keys: {', '.join(unknown)}")

    pid = data.get("id")
    if not isinstance(pid, str) or not _ID_RE.match(pid or ""):
        errors.append("id must be lowercase letters, digits, '-' or '_' (2-40 chars)")
    if not isinstance(data.get("name"), str) or not (data.get("name") or "").strip():
        errors.append("name is required")
    for key in ("description", "goal", "name_ar", "agent_type"):
        if key in data and not isinstance(data[key], str):
            errors.append(f"{key} must be a string")
    if data.get("agent_type") and data["agent_type"] not in KNOWN_AGENT_TYPES:
        errors.append(f"agent_type must be one of {', '.join(KNOWN_AGENT_TYPES)}")

    # weights
    weights = data.get("weights")
    if not isinstance(weights, dict):
        errors.append("weights must be an object")
    else:
        missing = [f for f in FEATURES if f not in weights]
        extra = [k for k in weights if k not in FEATURES]
        if missing:
            errors.append(f"weights missing features: {', '.join(missing)}")
        if extra:
            errors.append(f"weights has unknown features: {', '.join(extra)}")
        for name, value in weights.items():
            if name in FEATURES and (not _is_num(value) or value < 0):
                errors.append(f"weights.{name} must be a number >= 0")
        if all(_is_num(v) for v in weights.values()) and sum(weights.values()) <= 0:
            errors.append("weights must have at least one positive value")

    threshold = data.get("surrender_threshold", 0.35)
    if not _is_num(threshold) or not (0.0 <= threshold <= 1.0):
        errors.append("surrender_threshold must be a number in [0, 1]")
    for key, lo, hi in (("belief_gain", 0.0, 5.0), ("decay", 0.0, 1.0)):
        if key in data:
            v = data[key]
            if not _is_num(v) or not (lo < v <= hi):
                errors.append(f"{key} must be a number in ({lo:g}, {hi:g}]")

    # beliefs
    beliefs = data.get("beliefs", [])
    names: list = []
    if not isinstance(beliefs, list) or not beliefs:
        errors.append("beliefs must be a non-empty list")
        beliefs = []
    for i, b in enumerate(beliefs):
        where = f"beliefs[{i}]"
        if not isinstance(b, dict):
            errors.append(f"{where} must be an object")
            continue
        extra = sorted(set(b) - set(BELIEF_KEYS))
        if extra:
            errors.append(f"{where} has unknown keys: {', '.join(extra)}")
        name = b.get("name")
        if not isinstance(name, str) or not re.match(r"^[a-z][a-z0-9_]{1,39}$", name or ""):
            errors.append(f"{where}.name must be lowercase snake_case")
        elif name in names:
            errors.append(f"{where}.name {name!r} is duplicated")
        else:
            names.append(name)
        prior = b.get("prior", 0.5)
        if not _is_num(prior) or not (0.0 < prior < 1.0):
            errors.append(f"{where}.prior must be a number strictly between 0 and 1")
        conf = b.get("confidence", 0.5)
        if not _is_num(conf) or not (0.0 < conf <= 1.0):
            errors.append(f"{where}.confidence must be a number in (0, 1]")

    # prior experiences
    for i, e in enumerate(data.get("prior_experiences", []) or []):
        where = f"prior_experiences[{i}]"
        if not isinstance(e, dict):
            errors.append(f"{where} must be an object")
            continue
        extra = sorted(set(e) - set(EXPERIENCE_KEYS))
        if extra:
            errors.append(f"{where} has unknown keys: {', '.join(extra)}")
        if e.get("belief") not in names:
            errors.append(f"{where}.belief must name a belief of this persona")
        if not _is_num(e.get("outcome", 1.0)) or not (0.0 <= e.get("outcome", 1.0) <= 1.0):
            errors.append(f"{where}.outcome must be a number in [0, 1]")
        if not _is_num(e.get("weight", 1.0)) or e.get("weight", 1.0) < 0:
            errors.append(f"{where}.weight must be a number >= 0")

    # belief -> weight shifts
    shifts = data.get("belief_shifts", {})
    if shifts and not isinstance(shifts, dict):
        errors.append("belief_shifts must be an object")
    elif isinstance(shifts, dict):
        for belief, table in shifts.items():
            if belief not in names:
                errors.append(f"belief_shifts.{belief} is not a belief of this persona")
            if not isinstance(table, dict):
                errors.append(f"belief_shifts.{belief} must be an object of feature -> delta")
                continue
            for feature, delta in table.items():
                if feature not in FEATURES:
                    errors.append(f"belief_shifts.{belief} has unknown feature {feature!r}")
                elif not _is_num(delta) or not (-3.0 <= delta <= 3.0):
                    errors.append(f"belief_shifts.{belief}.{feature} must be a number in [-3, 3]")
    return errors


def load_persona(path: str) -> Persona:
    with open(path, "r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise PersonaError(f"{path} is not valid JSON: {exc}") from exc
    persona = Persona.from_dict(data)
    if persona.id != os.path.splitext(os.path.basename(path))[0]:
        raise PersonaError(f"{path}: id {persona.id!r} must match the file name")
    return persona


class PersonaMatrix:
    """The set of personas one simulation runs, in a stable order (the comparison matrix)."""

    def __init__(self, personas):
        self.personas = tuple(personas)
        ids = [p.id for p in self.personas]
        if len(set(ids)) != len(ids):
            raise PersonaError(f"duplicate persona ids: {ids}")
        if not self.personas:
            raise PersonaError("a persona matrix needs at least one persona")

    def __len__(self) -> int:
        return len(self.personas)

    def __iter__(self):
        return iter(self.personas)

    def __getitem__(self, index):
        if isinstance(index, int):
            return self.personas[index]
        return self.get(index)

    @property
    def ids(self) -> list:
        return [p.id for p in self.personas]

    def get(self, persona_id: str) -> Persona:
        for p in self.personas:
            if p.id == persona_id:
                return p
        raise KeyError(f"no persona {persona_id!r} in this matrix")

    def feature_matrix(self) -> dict:
        """{feature: {persona_id: weight}} - the table the frontend shows."""
        return {f: {p.id: round(p.weight(f), 4) for p in self.personas} for f in FEATURES}

    def to_dict(self) -> dict:
        return {"personas": [p.to_dict() for p in self.personas]}


def load_personas(directory: str | None = None) -> PersonaMatrix:
    """Load every ``*.json`` in the persona directory, sorted by file name so runs are reproducible."""
    directory = directory or PERSONA_DIR
    paths = sorted(os.path.join(directory, name) for name in os.listdir(directory) if name.endswith(".json"))
    if not paths:
        raise PersonaError(f"no persona files in {directory}")
    return PersonaMatrix(load_persona(p) for p in paths)
