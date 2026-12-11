"""Bayesian beliefs in log-odds, with decay and a confidence that resists evidence.

A belief is a probability about the site under test ("this shop shows me the price", "this site is worth my
details"). Each one starts from a prior with a confidence, is moved by what the agent actually sees, and forgets
old evidence as the session goes on.

The posterior is the Beta-Binomial one, in log-odds:

    prior      a0 = p0 * n0,  b0 = (1 - p0) * n0      n0 = confidence * PRIOR_STRENGTH
    evidence   a  = a0 + s,   b  = b0 + f             s, f = pseudo-counts the page added
    posterior  p  = a / (a + b),   L = log(a / b)     L is the log-odds reported in the events

An observation with log-likelihood-ratio ``log_lr`` and weight ``w`` votes with pseudo-counts
``s += w * sigmoid(log_lr)`` and ``f += w * (1 - sigmoid(log_lr))``: the direction and strength come from the
log-LR, the weight says how much this page is worth. Confidence is then a number a reader can defend - it is how
many pseudo-observations of prior the belief started with, so a confident belief moves less on the same page.
Decay multiplies the evidence counts (never the prior) by ``decay`` each step, which pulls the belief back toward
its prior when the session stops confirming it.

Why not the textbook ``L += log_lr``: that has no place for confidence at all, and mixing it with a shrinkage term
makes the posterior fall when the evidence rises (adding a small positive observation enlarges the normalizer that
the accumulated negative evidence is divided by). Counting pseudo-observations has neither problem and is still a
strictly Bayesian update.
"""
from dataclasses import dataclass, field
from math import exp, log

PRIOR_STRENGTH_SCALE = 10.0      # confidence 1.0 == ten pseudo-observations behind the prior
LOG_LR_LIMIT = 4.0               # no single page can move a belief more than this in log-odds
PROBABILITY_LIMIT = 0.02         # beliefs stay inside (0.02, 0.98): no certainty, ever

# Which signal means what, per belief name: {belief: {signal: (log_lr, weight)}}.
# A signal's own strength (0..1) multiplies the weight, so a weak signal is weak evidence.
EVIDENCE_RULES: dict = {
    "price_transparency": {
        "price_visible": (+1.20, 1.0),
        "price_expected_missing": (-1.45, 1.0),
    },
    "site_trustworthiness": {
        "trust_markers": (+0.85, 1.0),
        "secure_transport": (+0.35, 0.6),
    },
    "task_speed": {
        "slow_load": (-1.10, 1.0),
    },
    "interface_clarity": {
        "clutter": (-1.05, 1.0),
        "clear_headings": (+0.60, 0.7),
    },
    "effort_worth": {
        "form_heavy": (-0.80, 0.9),
        "dead_end": (-1.50, 1.0),
    },
    "navigation_predictability": {
        "dead_end": (-1.20, 1.0),
        "clear_headings": (+0.45, 0.6),
    },
    "accessibility_quality": {
        "clutter": (-0.70, 0.8),
        "clear_headings": (+0.55, 0.8),
    },
    "privacy_respect": {
        "secure_transport": (+0.30, 0.5),
        "trust_markers": (+0.55, 0.7),
    },
    "content_depth": {
        "clear_headings": (+0.40, 0.6),
        "dead_end": (-0.90, 0.8),
    },
}


def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + exp(-x))
    e = exp(x)
    return e / (1.0 + e)


def _logit(p: float) -> float:
    p = min(max(float(p), PROBABILITY_LIMIT), 1 - PROBABILITY_LIMIT)
    return log(p / (1 - p))


def _bounded(p: float) -> float:
    return min(max(float(p), PROBABILITY_LIMIT), 1 - PROBABILITY_LIMIT)


@dataclass
class Belief:
    """One mutable belief. ``successes``/``failures`` are the decaying pseudo-counts the evidence added."""
    name: str
    prior: float = 0.5
    confidence: float = 0.5          # prior strength, 0 < c <= 1 (c * PRIOR_STRENGTH pseudo-observations)
    decay: float = 0.75              # per-step forgetting factor, 0 < decay <= 1
    successes: float = 0.0           # pseudo-counts for the belief
    failures: float = 0.0            # pseudo-counts against it
    label: str = ""
    label_ar: str = ""

    def __post_init__(self) -> None:
        self.prior = _bounded(self.prior)
        self.confidence = min(max(float(self.confidence), 0.01), 1.0)
        self.decay = min(max(float(self.decay), 0.01), 1.0)

    @property
    def prior_strength(self) -> float:
        return self.confidence * PRIOR_STRENGTH_SCALE

    @property
    def prior_successes(self) -> float:
        return self.prior * self.prior_strength

    @property
    def prior_failures(self) -> float:
        return (1.0 - self.prior) * self.prior_strength

    @property
    def successes_total(self) -> float:
        return self.prior_successes + self.successes

    @property
    def failures_total(self) -> float:
        return self.prior_failures + self.failures

    @property
    def probability(self) -> float:
        a, b = self.successes_total, self.failures_total
        return _bounded(a / (a + b) if (a + b) > 0 else self.prior)

    @property
    def prior_log_odds(self) -> float:
        return _logit(self.prior)

    @property
    def log_odds(self) -> float:
        return log(max(self.successes_total, 1e-9) / max(self.failures_total, 1e-9))

    @property
    def evidence(self) -> float:
        """Signed net evidence in pseudo-observations: > 0 supports the belief, < 0 contradicts it."""
        return self.successes - self.failures

    @property
    def n_eff(self) -> float:
        return self.successes + self.failures

    @property
    def evidence_confidence(self) -> float:
        """How much of the posterior comes from evidence rather than the prior, in [0, 1)."""
        n0 = self.prior_strength
        return self.n_eff / (n0 + self.n_eff)

    def update(self, log_lr: float, weight: float = 1.0) -> float:
        """Add one observation. Returns the change in probability it caused."""
        weight = max(0.0, float(weight))
        if weight == 0.0:
            return 0.0
        before = self.probability
        support = _sigmoid(max(-LOG_LR_LIMIT, min(LOG_LR_LIMIT, float(log_lr))))
        self.successes += weight * support
        self.failures += weight * (1.0 - support)
        return self.probability - before

    def decay_step(self) -> None:
        """Forget a little: the evidence counts shrink, the prior does not."""
        self.successes *= self.decay
        self.failures *= self.decay
        if self.successes < 1e-9:
            self.successes = 0.0
        if self.failures < 1e-9:
            self.failures = 0.0

    def snapshot(self) -> dict:
        return {"name": self.name, "probability": round(self.probability, 6),
                "log_odds": round(self.log_odds, 6), "confidence": round(self.evidence_confidence, 6)}

    def to_dict(self) -> dict:
        return {"name": self.name, "prior": self.prior, "confidence": self.confidence, "decay": self.decay,
                "successes": round(self.successes, 6), "failures": round(self.failures, 6),
                "label": self.label, "label_ar": self.label_ar}


@dataclass(frozen=True)
class BeliefDelta:
    """One belief's movement during one step, as recorded in the step event."""
    belief: str
    before: float
    after: float
    log_odds_delta: float
    evidence: float
    signal: str = ""

    @property
    def size(self) -> float:
        return abs(self.after - self.before)

    def to_dict(self) -> dict:
        return {"belief": self.belief, "before": round(self.before, 6), "after": round(self.after, 6),
                "log_odds_delta": round(self.log_odds_delta, 6), "evidence": round(self.evidence, 6),
                "signal": self.signal}

    @classmethod
    def from_dict(cls, data: dict) -> "BeliefDelta":
        return cls(belief=data["belief"], before=float(data["before"]), after=float(data["after"]),
                   log_odds_delta=float(data.get("log_odds_delta", 0.0)),
                   evidence=float(data.get("evidence", 0.0)), signal=data.get("signal", ""))


@dataclass
class BeliefState:
    """The beliefs of one agent during one run. Mutated step by step; the events record every move."""
    beliefs: dict = field(default_factory=dict)

    @classmethod
    def from_persona(cls, persona) -> "BeliefState":
        """Build from a persona, then let its prior experiences count as evidence before the run starts."""
        state = cls({spec.name: Belief(name=spec.name, prior=spec.prior, confidence=spec.confidence,
                                       decay=persona.decay, label=spec.label, label_ar=spec.label_ar)
                     for spec in persona.beliefs})
        for exp in persona.prior_experiences:
            belief = state.beliefs.get(exp.belief)
            if belief is not None and exp.weight > 0:
                belief.update(_logit(max(PROBABILITY_LIMIT, min(1 - PROBABILITY_LIMIT, exp.outcome))),
                              exp.weight)
        return state

    def get(self, name: str) -> Belief | None:
        return self.beliefs.get(name)

    def probabilities(self) -> dict:
        return {name: b.probability for name, b in self.beliefs.items()}

    def decay(self) -> None:
        for belief in self.beliefs.values():
            belief.decay_step()

    def update_from_signals(self, signals: dict, rules: dict | None = None) -> list:
        """Interpret one page's signals. Returns one delta per belief that actually moved."""
        rules = EVIDENCE_RULES if rules is None else rules
        deltas: list = []
        for name, belief in self.beliefs.items():
            before = belief.probability
            moved_by, total_lr, strongest = "", 0.0, 0.0
            for signal, (log_lr, weight) in (rules.get(name) or {}).items():
                strength = float(signals.get(signal, 0.0) or 0.0)
                if strength <= 0.0:
                    continue
                w = weight * strength
                belief.update(log_lr, w)
                total_lr += log_lr * w
                if abs(log_lr) * w > strongest:      # the signal that did most of the work
                    strongest, moved_by = abs(log_lr) * w, signal
            after = belief.probability
            if abs(after - before) > 1e-9:
                deltas.append(BeliefDelta(belief=name, before=before, after=after,
                                          log_odds_delta=belief.log_odds - _logit(before),
                                          evidence=total_lr, signal=moved_by))
        return deltas

    def to_dict(self) -> dict:
        return {name: b.to_dict() for name, b in self.beliefs.items()}
