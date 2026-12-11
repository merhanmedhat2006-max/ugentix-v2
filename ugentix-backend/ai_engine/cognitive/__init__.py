"""Cognitive persona layer: virtual users with weights, beliefs and a decision rule that is arithmetic, not a prompt.

Public API (nothing here imports the browser, the LLM or the database):

    persona      Persona, PersonaMatrix, load_personas, validate_persona
    features     page_features, option_features, FeatureVector, FEATURES
    scoring      utility, score_options, choose, effective_weights, should_surrender
    beliefs      Belief, BeliefState, BeliefDelta, EVIDENCE_RULES
    events       record_step, StepEvent, Friction, AgentRun
    comparison   compare_runs, ComparisonReport, FrictionPoint, abandonment_agreement

A minimal run of one persona over one page:

    from ai_engine.cognitive import load_personas, BeliefState, record_step
    persona = load_personas().get("price_seeker")
    state = BeliefState.from_persona(persona)
    event = record_step("agent_1", persona, state, page_dict, options, step=1)
    event.chosen, event.surrendered, [f.kind for f in event.frictions]
"""
from .beliefs import EVIDENCE_RULES, Belief, BeliefDelta, BeliefState
from .comparison import (INSUFFICIENT, PERSONA_SPECIFIC, UNIVERSAL, ComparisonReport, FrictionPoint,
                         abandonment_agreement, compare_runs, page_key, surrender_points)
from .events import AgentRun, Friction, StepEvent, record_step
from .features import FEATURES, FEATURE_LABELS_AR, FeatureVector, PageFeatures, option_features, page_features, \
    page_signals
from .persona import (KNOWN_AGENT_TYPES, PERSONA_DIR, BeliefSpec, Persona, PersonaError, PersonaMatrix,
                      PriorExperience, load_persona, load_personas, validate_persona)
from .scoring import (choose, choice_probabilities, dominant_feature, effective_weights, normalize_weights,
                      score_options, should_surrender, utility)

__all__ = [
    "EVIDENCE_RULES", "Belief", "BeliefDelta", "BeliefState",
    "INSUFFICIENT", "PERSONA_SPECIFIC", "UNIVERSAL", "ComparisonReport", "FrictionPoint",
    "abandonment_agreement", "compare_runs", "page_key", "surrender_points",
    "AgentRun", "Friction", "StepEvent", "record_step",
    "FEATURES", "FEATURE_LABELS_AR", "FeatureVector", "PageFeatures", "option_features", "page_features",
    "page_signals",
    "KNOWN_AGENT_TYPES", "PERSONA_DIR", "BeliefSpec", "Persona", "PersonaError", "PersonaMatrix",
    "PriorExperience", "load_persona", "load_personas", "validate_persona",
    "choose", "choice_probabilities", "dominant_feature", "effective_weights", "normalize_weights",
    "score_options", "should_surrender", "utility",
]
