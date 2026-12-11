"""The decision model: a weighted linear utility, an explicit choice rule, an explicit surrender rule.

The LLM proposes options; this module decides. Every decision is arithmetic a reader can redo by hand:

    utility(option) = sum over features of  w[feature] * v[option][feature]

with weights normalized to sum to 1 and feature values in [0, 1], so utility is always in [0, 1] and "0.42" means
the same thing for every persona. The persona's beliefs shift the weights before scoring (see ``effective_weights``),
which is the mechanism the whole idea rests on: what the agent just saw changes what it pays attention to next.
"""
from math import exp

from .features import FEATURES, FeatureVector

FRICTION_BAND = 0.12        # "nothing good here" = the best option is within this of the surrender threshold
GAIN_LIMIT = 3.0            # cap on a belief's weight shift, so one belief can never swamp the persona
SOFTMAX_TEMPERATURE = 0.10  # only for the logged distribution; the choice itself is deterministic argmax


def normalize_weights(weights: dict) -> dict:
    out = {f: max(0.0, float(weights.get(f, 0.0) or 0.0)) for f in FEATURES}
    total = sum(out.values())
    if total <= 0:
        raise ValueError("weights must have at least one positive value")
    return {f: v / total for f, v in out.items()}


def belief_shifts(probabilities: dict, shifts: dict) -> dict:
    """Signed per-feature pull from beliefs: +delta means "more weight when this belief is high".

    The pull of a belief is its distance from 0.5, doubled, so a belief nobody has decided about (0.5) moves
    nothing and a strong belief moves the weight by at most ``delta``.
    """
    out = {f: 0.0 for f in FEATURES}
    for belief, table in (shifts or {}).items():
        p = probabilities.get(belief)
        if p is None:
            continue
        pull = 2.0 * float(p) - 1.0
        for feature, delta in (table or {}).items():
            if feature in out:
                out[feature] += pull * float(delta)
    return {f: max(-GAIN_LIMIT, min(GAIN_LIMIT, v)) for f, v in out.items()}


def effective_weights(base_weights: dict, probabilities: dict, shifts: dict, gain: float = 1.0) -> dict:
    """The persona's weights after its beliefs have had their say, renormalized to sum to 1.

    ``w'[f] = w[f] * exp(gain * shift[f])`` then normalized. Multiplicative so a weight can never flip sign and a
    zero weight stays zero: a persona that does not care about price at all does not start caring because a page
    annoyed it.
    """
    base = normalize_weights(base_weights)
    shift = belief_shifts(probabilities, shifts)
    scaled = {f: base[f] * exp(gain * shift[f]) for f in FEATURES}
    total = sum(scaled.values())
    if total <= 0:
        return base
    return {f: v / total for f, v in scaled.items()}


def utility(weights: dict, features) -> float:
    """Weighted sum. ``features`` is a FeatureVector or a {feature: value} dict."""
    values = features.values() if isinstance(features, FeatureVector) else features
    return sum(float(weights.get(f, 0.0)) * float(values.get(f, 0.0)) for f in FEATURES)


def score_options(weights: dict, options: list) -> dict:
    """{option id: utility}, in the order the options were given (so ties break the same way every run)."""
    return {str(o["id"]): round(utility(weights, o["features"]), 6) for o in options}


def choose(scores: dict, options: list) -> tuple:
    """Highest utility wins; a tie goes to the option that came first. Returns (option id, utility)."""
    if not scores:
        raise ValueError("no options to choose from")
    order = [str(o["id"]) for o in options]
    best = max(order, key=lambda oid: (scores[oid], -order.index(oid)))
    return best, scores[best]


def choice_probabilities(scores: dict, temperature: float = SOFTMAX_TEMPERATURE) -> dict:
    """Softmax over utilities, for the log only: it shows how close the runner-up was."""
    if not scores:
        return {}
    t = max(1e-6, float(temperature))
    top = max(scores.values())
    exps = {oid: exp((u - top) / t) for oid, u in scores.items()}
    total = sum(exps.values())
    return {oid: round(v / total, 6) for oid, v in exps.items()}


def should_surrender(best_utility: float, persona) -> bool:
    """The persona leaves when the best thing on offer is worth less than its threshold."""
    return float(best_utility) < float(persona.surrender_threshold)


def is_friction(best_utility: float, persona) -> bool:
    """Inside the band above the threshold: not leaving yet, but nothing here is worth much."""
    return float(best_utility) < float(persona.surrender_threshold) + FRICTION_BAND


def dominant_feature(weights: dict, features) -> str:
    """The feature that hurt most: the largest weighted shortfall (1 - value). Ties follow FEATURES order."""
    values = features.values() if isinstance(features, FeatureVector) else features
    best, best_score = FEATURES[0], -1.0
    for f in FEATURES:
        score = float(weights.get(f, 0.0)) * (1.0 - float(values.get(f, 0.0)))
        if score > best_score + 1e-12:
            best, best_score = f, score
    return best


def belief_collapse(deltas, limit: float = 0.25) -> list:
    """Beliefs that moved by more than ``limit`` in one step: the page told the agent something big."""
    return [d for d in deltas if d.size >= limit]
