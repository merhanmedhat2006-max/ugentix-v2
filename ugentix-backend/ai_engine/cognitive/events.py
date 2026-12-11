"""What one agent did at one step, and what a whole run of that agent looks like.

A ``StepEvent`` is the unit of evidence: the scores of every option the agent could see, the one it took, how its
beliefs moved, the friction it hit and whether it gave up. It is JSON-safe in both directions, because the next PR
stores it in a database column and the report reads it back. Nothing here calls a model or a browser.

The step is recorded in a fixed order, and the order is the argument the research note makes:

    1. decay old evidence          (a memory of the site fades if the site stops confirming it)
    2. read this page's signals    (beliefs move: Bayesian update in log-odds)
    3. shift the weights           (what the agent now believes changes what it cares about)
    4. score the options           (weighted linear utility, plain arithmetic)
    5. choose, then decide to stay (argmax; leave if the best option is below the persona's threshold)
"""
from dataclasses import dataclass, field

from . import features as features_mod
from . import scoring
from .beliefs import BeliefDelta, BeliefState


@dataclass(frozen=True)
class Friction:
    """One thing that went wrong for one persona at one page, with the feature that caused it."""
    kind: str                       # dead_end | surrender | low_utility | failed_action | belief_drop
    page_url: str
    feature: str                    # speed | price | trust | clarity | effort
    severity: float = 0.0           # 0..1: how far below the persona's bar the best option was
    detail: str = ""
    belief: str = ""                # set for belief_drop

    def to_dict(self) -> dict:
        return {"kind": self.kind, "page_url": self.page_url, "feature": self.feature,
                "severity": round(self.severity, 6), "detail": self.detail, "belief": self.belief}

    @classmethod
    def from_dict(cls, data: dict) -> "Friction":
        return cls(kind=data["kind"], page_url=data.get("page_url", ""), feature=data.get("feature", ""),
                   severity=float(data.get("severity", 0.0)), detail=data.get("detail", ""),
                   belief=data.get("belief", ""))


@dataclass(frozen=True)
class StepEvent:
    """Everything one agent knew and did at one step. Immutable, JSON-safe."""
    agent_id: str
    persona_id: str
    step: int
    page_url: str
    option_scores: dict = field(default_factory=dict)     # option id -> utility
    chosen: str = ""
    chosen_label: str = ""
    chosen_action: str = ""
    chosen_utility: float = 0.0
    threshold: float = 0.0
    choice_probability: float = 1.0
    weights: dict = field(default_factory=dict)           # effective weights used for the scores
    belief_deltas: tuple = ()
    frictions: tuple = ()
    surrendered: bool = False
    surrender_reason: str = ""
    signals: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id, "persona_id": self.persona_id, "step": self.step,
            "page_url": self.page_url, "option_scores": dict(self.option_scores),
            "chosen": self.chosen, "chosen_label": self.chosen_label, "chosen_action": self.chosen_action,
            "chosen_utility": round(self.chosen_utility, 6), "threshold": round(self.threshold, 6),
            "choice_probability": round(self.choice_probability, 6),
            "weights": {k: round(v, 6) for k, v in self.weights.items()},
            "belief_deltas": [d.to_dict() for d in self.belief_deltas],
            "frictions": [f.to_dict() for f in self.frictions],
            "surrendered": self.surrendered, "surrender_reason": self.surrender_reason,
            "signals": {k: round(v, 6) for k, v in self.signals.items()},
        }

    @classmethod
    def from_dict(cls, data: dict) -> "StepEvent":
        return cls(
            agent_id=data.get("agent_id", ""), persona_id=data.get("persona_id", ""),
            step=int(data.get("step", 0)), page_url=data.get("page_url", ""),
            option_scores={k: float(v) for k, v in (data.get("option_scores") or {}).items()},
            chosen=data.get("chosen", ""), chosen_label=data.get("chosen_label", ""),
            chosen_action=data.get("chosen_action", ""), chosen_utility=float(data.get("chosen_utility", 0.0)),
            threshold=float(data.get("threshold", 0.0)),
            choice_probability=float(data.get("choice_probability", 1.0)),
            weights={k: float(v) for k, v in (data.get("weights") or {}).items()},
            belief_deltas=tuple(BeliefDelta.from_dict(d) for d in data.get("belief_deltas") or ()),
            frictions=tuple(Friction.from_dict(f) for f in data.get("frictions") or ()),
            surrendered=bool(data.get("surrendered", False)), surrender_reason=data.get("surrender_reason", ""),
            signals={k: float(v) for k, v in (data.get("signals") or {}).items()},
        )


@dataclass
class AgentRun:
    """One persona's whole session on one site."""
    agent_id: str
    persona_id: str
    events: list = field(default_factory=list)

    def add(self, event: StepEvent) -> StepEvent:
        self.events.append(event)
        return event

    @property
    def steps(self) -> int:
        return len(self.events)

    @property
    def surrendered(self) -> bool:
        return any(e.surrendered for e in self.events)

    @property
    def surrender_event(self):
        return next((e for e in self.events if e.surrendered), None)

    @property
    def surrender_url(self) -> str:
        event = self.surrender_event
        return event.page_url if event else ""

    @property
    def surrender_step(self):
        event = self.surrender_event
        return event.step if event else None

    def pages_visited(self) -> list:
        seen: list = []
        for e in self.events:
            if e.page_url not in seen:
                seen.append(e.page_url)
        return seen

    def frictions(self) -> list:
        return [f for e in self.events for f in e.frictions]

    def to_dict(self) -> dict:
        return {"agent_id": self.agent_id, "persona_id": self.persona_id,
                "events": [e.to_dict() for e in self.events]}

    @classmethod
    def from_dict(cls, data: dict) -> "AgentRun":
        return cls(agent_id=data.get("agent_id", ""), persona_id=data.get("persona_id", ""),
                   events=[StepEvent.from_dict(e) for e in data.get("events") or ()])


def _option_view(option: dict, page) -> dict:
    """Normalize an option dict into the shape scoring expects (features always a FeatureVector)."""
    feats = option.get("features")
    if not isinstance(feats, features_mod.FeatureVector):
        feats = features_mod.option_features(option, page)
    return {"id": str(option["id"]), "action": str(option.get("action") or option.get("kind") or "click"),
            "label": str(option.get("label") or option.get("text") or ""), "features": feats}


def record_step(agent_id: str, persona, state: BeliefState, page: dict, options: list, step: int = 1,
                action_results: dict | None = None) -> StepEvent:
    """Score one page for one persona, pick an option, and record everything that led there.

    ``options`` is a list of ``{"id", "action"|"kind", "label"|"text", "features"?}``. When ``features`` is
    missing it is computed from the page (``features.option_features``), so a caller that already knows the
    numbers can pass them instead. ``action_results`` maps option id -> bool for the browser's outcome.
    """
    page_feats = features_mod.page_features(page)
    views = [_option_view(o, page_feats) for o in (options or [])]

    state.decay()                                                    # 1. forget a little
    deltas = state.update_from_signals(page_feats.signals)           # 2. beliefs move
    weights = scoring.effective_weights(persona.weights, state.probabilities(),
                                        persona.belief_shifts, persona.belief_gain)   # 3. attention shifts

    frictions: list = []
    if not views:                                                    # 5a. nothing to do at all
        frictions.append(Friction("dead_end", page_feats.url, scoring.dominant_feature(weights, page_feats.features),
                                  severity=1.0, detail="No usable control on the page."))
        return StepEvent(agent_id=agent_id, persona_id=persona.id, step=step, page_url=page_feats.url,
                         threshold=persona.surrender_threshold, weights=weights, belief_deltas=tuple(deltas),
                         frictions=tuple(frictions), surrendered=True, surrender_reason="dead_end",
                         signals=page_feats.signals)

    scores = scoring.score_options(weights, views)                   # 4. linear utility
    chosen, best = scoring.choose(scores, views)
    chosen_view = next(v for v in views if v["id"] == chosen)
    probabilities = scoring.choice_probabilities(scores)

    surrendered, reason = False, ""
    if scoring.should_surrender(best, persona):                      # 5b. the bar was not met
        surrendered, reason = True, "below_threshold"
        frictions.append(Friction("surrender", page_feats.url,
                                  scoring.dominant_feature(weights, chosen_view["features"]),
                                  severity=max(0.0, min(1.0, persona.surrender_threshold - best)),
                                  detail=f"Best option scored {best:.3f} against a bar of "
                                         f"{persona.surrender_threshold:.3f}."))
    elif scoring.is_friction(best, persona):
        frictions.append(Friction("low_utility", page_feats.url,
                                  scoring.dominant_feature(weights, chosen_view["features"]),
                                  severity=max(0.0, min(1.0, persona.surrender_threshold + scoring.FRICTION_BAND - best)),
                                  detail=f"Nothing on this page was worth much ({best:.3f})."))

    if action_results is not None and action_results.get(chosen) is False:
        frictions.append(Friction("failed_action", page_feats.url,
                                  scoring.dominant_feature(weights, chosen_view["features"]),
                                  severity=0.5, detail=f'The control "{chosen_view["label"]}" did not work.'))

    for delta in scoring.belief_collapse(deltas):
        frictions.append(Friction("belief_drop", page_feats.url, "", severity=delta.size,
                                  detail=f"{delta.belief} fell from {delta.before:.2f} to {delta.after:.2f}.",
                                  belief=delta.belief))

    return StepEvent(
        agent_id=agent_id, persona_id=persona.id, step=step, page_url=page_feats.url,
        option_scores=scores, chosen=chosen, chosen_label=chosen_view["label"],
        chosen_action=chosen_view["action"], chosen_utility=best, threshold=persona.surrender_threshold,
        choice_probability=probabilities.get(chosen, 1.0), weights=weights,
        belief_deltas=tuple(deltas), frictions=tuple(frictions), surrendered=surrendered,
        surrender_reason=reason, signals=page_feats.signals)
