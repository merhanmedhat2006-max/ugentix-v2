"""The seam between a run and the cognitive package (``ai_engine.cognitive``).

The package holds the arithmetic: persona weights, Bayesian beliefs, a weighted linear utility, a surrender rule
and the universal / persona-specific comparison. This module only moves data across the seam:

    Observation (browser)  ->  page dict        (``page_dict``)
    model options          ->  scored options   (``CognitiveAgent.choose``)
    chosen option          ->  the action taken (the Decision the agent executes)
    the run's events       ->  the comparison   (``compare_runs``)

Nothing here calls a model or a browser, and every call is failure-tolerant: if a persona cannot be loaded the
engine keeps running with the model's own pick, exactly as it did before this layer existed.

One model call per step. The model proposes a handful of candidate actions and rates each one; this layer keeps the
options it rated as plausible (within ``RATING_BAND`` of its own best) and lets the persona's arithmetic choose among
them. The model's rating narrows the field; it does not decide the winner, and the recorded scores show both.
"""
from __future__ import annotations

import logging
from dataclasses import replace

from .cognitive import (FEATURES, AgentRun, BeliefState, Friction, Persona, PersonaError, PersonaMatrix,
                        StepEvent, compare_runs, features, load_personas, scoring)
from .models import Observation

log = logging.getLogger("ugentix.cognitive")

RATING_BAND = 0.15      # options within this of the model's own best rating stay in the running
SURRENDER_MIN_STEPS = 3  # a persona has to have looked at something before it may give up
DEFAULT_PERSONA = {      # agent type -> the persona that represents it when the frontend names none
    "ExplorerAgent": "explorer",
    "GoalOrientedAgent": "price_seeker",
    "FrustratedAgent": "clutter_lost",
    "AccessibilityAgent": "keyboard_user",
}

_matrix: PersonaMatrix | None = None
_matrix_loaded = False


def persona_matrix() -> PersonaMatrix | None:
    """The personas shipped with the package, loaded once. None when they cannot be read (never fatal)."""
    global _matrix, _matrix_loaded
    if not _matrix_loaded:
        _matrix_loaded = True
        try:
            _matrix = load_personas()
        except (PersonaError, OSError) as exc:  # a broken install must not take a simulation down with it
            log.warning("cognitive personas unavailable: %s", exc)
            _matrix = None
    return _matrix


def persona_for_agent(agent_type: str, agent_settings: dict | None = None) -> Persona | None:
    """The persona for one agent: an explicit ``persona_id`` wins, otherwise the agent type's default."""
    matrix = persona_matrix()
    if matrix is None:
        return None
    wanted = str((agent_settings or {}).get("persona_id") or "").strip()
    if wanted:
        try:
            return matrix.get(wanted)
        except KeyError:
            log.warning("unknown persona_id %r; falling back to the default for %s", wanted, agent_type)
    default = DEFAULT_PERSONA.get(agent_type)
    if default and default in matrix.ids:
        return matrix.get(default)
    return next((p for p in matrix if p.agent_type == agent_type), None)


def page_dict(obs: Observation, load_ms: float | None = None) -> dict:
    """The page facts the feature extractor reads, taken from what the agent already observed."""
    return {
        "url": obs.url, "title": obs.title, "lang": obs.lang, "text": obs.text[:1600],
        "headings": list(obs.headings or []), "links": list(obs.links or []), "buttons": list(obs.buttons or []),
        "inputs": list(obs.inputs or []), "forms": list(obs.forms or []),
        "unnamed_controls": list(obs.unnamed_controls or []), "unlabeled_inputs": list(obs.unlabeled_inputs or []),
        "load_ms": load_ms,
    }


class CognitiveAgent:
    """One agent's persona state for the length of one run."""

    def __init__(self, agent_id: str, agent_type: str, agent_settings: dict | None = None):
        self.agent_id = agent_id
        self.persona: Persona | None = persona_for_agent(agent_type, agent_settings)
        self.state: BeliefState | None = BeliefState.from_persona(self.persona) if self.persona else None
        self.run: AgentRun | None = AgentRun(agent_id, self.persona.id) if self.persona else None

    @property
    def enabled(self) -> bool:
        return self.persona is not None and self.state is not None and self.run is not None

    @property
    def persona_id(self) -> str:
        return self.persona.id if self.persona else ""

    # --- one step ---------------------------------------------------------------------------------------------
    def choose(self, obs: Observation, options: list[dict], step: int,
               load_ms: float | None = None) -> tuple[dict | None, StepEvent | None]:
        """Score the model's options for this persona and pick one.

        ``options`` is ``[{"id", "action", "label", "rating"}]`` where ``id`` is the caller's own handle for the
        option. Returns ``(chosen option or None, the recorded StepEvent or None)``. ``None`` means this layer
        abstains and the caller keeps the model's own pick.
        """
        if not self.enabled or not options:
            return None, None
        candidates = self._plausible(options)
        page = page_dict(obs, load_ms)
        event = self.record(obs, candidates, step, page)
        if event is None:
            return None, None
        chosen = next((o for o in candidates if str(o["id"]) == event.chosen), None)
        return chosen, event

    def record(self, obs: Observation, options: list[dict], step: int, page: dict | None = None) -> StepEvent | None:
        """Run one step of the package and append it to this agent's run."""
        if not self.enabled:
            return None
        try:
            event = self._record(obs, options, step, page or page_dict(obs))
        except Exception as exc:  # arithmetic must never take a simulation down
            log.warning("cognitive step failed for %s: %s", self.agent_id, exc)
            return None
        self.run.add(event)
        return event

    def _record(self, obs: Observation, options: list[dict], step: int, page: dict) -> StepEvent:
        from .cognitive import record_step
        scored = [{"id": str(o["id"]), "action": o.get("action") or "click",
                   "label": o.get("label") or o.get("text") or "", "kind": o.get("kind") or "link",
                   "type": o.get("type")} for o in options]
        event = record_step(self.agent_id, self.persona, self.state, page, scored, step=step)
        # A persona may not give up before it has seen anything: the bar applies from SURRENDER_MIN_STEPS on.
        if event.surrendered and step < SURRENDER_MIN_STEPS:
            event = replace(event, surrendered=False, surrender_reason="",
                            frictions=tuple(f for f in event.frictions if f.kind != "surrender"))
        return event

    def _plausible(self, options: list[dict]) -> list[dict]:
        """Keep the options the model itself rated as plausible; everything when it rated none of them."""
        ratings = [o.get("rating") for o in options]
        numeric = [float(r) for r in ratings if isinstance(r, (int, float)) and not isinstance(r, bool)]
        if not numeric:
            return list(options)
        best = max(numeric)
        kept = [o for o in options
                if not isinstance(o.get("rating"), (int, float)) or isinstance(o.get("rating"), bool)
                or float(o["rating"]) >= best - RATING_BAND]
        return kept or list(options)

    def note_result(self, ok: bool) -> None:
        """The browser's verdict on the action that was just executed (a failed control is friction)."""
        if not self.enabled or not self.run.events:
            return
        event = self.run.events[-1]
        if ok or any(f.kind == "failed_action" for f in event.frictions):
            return
        friction = Friction("failed_action", event.page_url, "", severity=0.5,
                            detail=f'The control "{event.chosen_label}" did not work.')
        self.run.events[-1] = replace(event, frictions=event.frictions + (friction,))

    # --- what the rest of the engine reads ----------------------------------------------------------------
    def events(self) -> list[dict]:
        return [e.to_dict() for e in (self.run.events if self.run else [])]

    def summary(self) -> dict:
        if not self.enabled:
            return {"persona_id": "", "events": 0, "surrendered": False}
        return {"persona_id": self.persona_id, "persona": self.persona.name,
                "events": self.run.steps, "surrendered": self.run.surrendered,
                "surrender_page": self.run.surrender_url, "surrender_step": self.run.surrender_step,
                "beliefs": {name: round(b.probability, 4) for name, b in self.state.beliefs.items()},
                "weights": {f: round(w, 4) for f, w in self.persona.weights.items()}}


def compare(runs: list[AgentRun], persona_ids: list[str] | None = None) -> dict:
    """The comparison section for the report: who hit what, and where each persona gave up."""
    runs = [r for r in runs if r is not None and r.events]
    if not runs:
        return {}
    ids = persona_ids or [r.persona_id for r in runs]
    report = compare_runs(runs, ids)
    out = report.to_dict()
    out["headline_lines"] = report.headline_lines()
    out["feature_counts"] = report.feature_counts()
    out["by_persona"] = {pid: {"surrendered": pid in {p for p, v in out["surrender_map"].items() if v.get("page_url")},
                               "affected_points": len(report.for_persona(pid))} for pid in ids}
    return out


def friction_points(comparison: dict) -> list[dict]:
    """Flatten a comparison dict into (page, persona, kind) triples, for the behaviour graph's AFFECTS edges."""
    return [{"page_url": p.get("page_url", ""), "kind": p.get("kind", ""), "persona_id": pid}
            for p in comparison.get("points", []) for pid in p.get("personas_affected", [])]


def score_preview(persona: Persona, page: dict, options: list[dict]) -> dict:
    """Scores one page's options for one persona without recording anything (used by the tests and the dashboard preview)."""
    state = BeliefState.from_persona(persona)
    feats = features.page_features(page)
    weights = scoring.effective_weights(persona.weights, state.probabilities(), persona.belief_shifts,
                                        persona.belief_gain)
    views = [{"id": str(o["id"]), "features": features.option_features(o, feats)} for o in options]
    return scoring.score_options(weights, views)
