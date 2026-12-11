"""Tests for the cognitive persona layer (ai_engine/cognitive/).

Pure logic: no browser, no model, no network. Every number here is arithmetic a reader can check by hand, which is
the point of the package - a persona-specific finding has to be reproducible before it can be believed.

Run with the repo's own command: ``python -m pytest -q`` from ``ugentix-backend``.
"""
import copy
import json
import os

import pytest

from ai_engine.cognitive import (INSUFFICIENT, PERSONA_SPECIFIC, UNIVERSAL, AgentRun, Belief, BeliefState,
                                 ComparisonReport, Persona, PersonaError, PersonaMatrix, StepEvent, compare_runs,
                                 effective_weights, load_personas, normalize_weights, option_features, page_features,
                                 page_key, record_step, surrender_points, abandonment_agreement, choose,
                                 choice_probabilities, dominant_feature, score_options, should_surrender, utility,
                                 validate_persona)
from ai_engine.cognitive.features import CEILING, FLOOR, NEUTRAL, FeatureVector
from ai_engine.cognitive.persona import BELIEF_KEYS, PERSONA_DIR, SCHEMA_PATH, TOP_LEVEL_KEYS, load_persona

MATRIX = load_personas()
PERSONAS = list(MATRIX)
BY_ID = {p.id: p for p in PERSONAS}

GOOD_PAGE = {
    "url": "https://shop.test/pricing",
    "title": "Pricing - Pro plan",
    "text": "Pro plan $29 per month. Read our privacy policy and terms. Contact support any time.",
    "links": [{"text": "Start free trial"}, {"text": "Contact sales"}],
    "buttons": [],
    "inputs": [],
    "headings": 2,
    "load_ms": 700,
}

BAD_FORM_PAGE = {
    "url": "https://shop.test/signup",
    "title": "",
    "text": "Create your account.",
    "links": [{"text": "Create account"}, {"text": "Cancel"}],
    "buttons": [],
    "inputs": [{"type": "text"}, {"type": "text"}, {"type": "text"}, {"type": "email"}, {"type": "text"}],
    "forms": [{"index": 0}],
    "headings": 0,
    "unnamed_controls": ["button", "link", "div"],
    "unlabeled_inputs": ["field 1", "field 2", "field 3"],
    "load_ms": 900,
}

HIDDEN_PRICE_PAGE = {
    "url": "https://shop.test/product",
    "title": "Pro plan",
    "text": "Our Pro plan. Contact sales for a quote.",
    "links": [{"text": "Sign up"}, {"text": "Contact sales"}],
    "buttons": [],
    "inputs": [],
    "headings": 1,
    "load_ms": 700,
}

TWO_LINKS = [{"id": "1", "action": "click", "kind": "link", "label": "Sign up"},
             {"id": "2", "action": "click", "kind": "link", "label": "Contact sales"}]


def run_persona(persona, pages, agent_id=None):
    """Walk one persona through a list of pages, following the chosen option's "next" page."""
    state = BeliefState.from_persona(persona)
    run = AgentRun(agent_id or f"agent_{persona.id}", persona.id)
    page_id = pages["start"]
    for step in range(1, 9):
        node = pages["pages"][page_id]
        options = [{"id": o["id"], "action": "click", "kind": "link", "label": o["label"]} for o in node["options"]]
        event = record_step(run.agent_id, persona, state, node["page"], options, step=step)
        run.add(event)
        if event.surrendered:
            break
        nxt = next((o.get("next") for o in node["options"] if o["id"] == event.chosen), None)
        if not nxt:
            break
        page_id = nxt
    return run


# --------------------------------------------------------------------------------------------------------------
# persona files and the schema
# --------------------------------------------------------------------------------------------------------------

def test_persona_files_load_and_are_normalized():
    assert len(MATRIX) == 5
    assert MATRIX.ids == sorted(MATRIX.ids)
    for persona in PERSONAS:
        assert abs(sum(persona.weights.values()) - 1.0) < 1e-9, persona.id
        assert 0.0 <= persona.surrender_threshold <= 1.0
        assert persona.beliefs and persona.belief_names()
        assert persona.goal and persona.description and persona.name_ar


def test_persona_weights_match_their_source_files():
    for name in os.listdir(PERSONA_DIR):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(PERSONA_DIR, name), encoding="utf-8") as fh:
            raw = json.load(fh)
        persona = BY_ID[raw["id"]]
        total = sum(raw["weights"].values())
        for feature, value in raw["weights"].items():
            assert abs(persona.weight(feature) - value / total) < 1e-9


def test_schema_file_describes_the_same_shape_as_the_validator():
    with open(SCHEMA_PATH, encoding="utf-8") as fh:
        schema = json.load(fh)
    assert schema["$schema"].endswith("2020-12/schema")
    assert set(schema["required"]) <= set(TOP_LEVEL_KEYS)
    assert set(schema["properties"]) == set(TOP_LEVEL_KEYS)
    assert set(schema["$defs"]["belief"]["required"]) <= set(BELIEF_KEYS)
    assert set(schema["properties"]["weights"]["properties"]) == {"speed", "price", "trust", "clarity", "effort"}


def test_persona_roundtrip_is_lossless():
    for persona in PERSONAS:
        again = Persona.from_dict(persona.to_dict())
        assert again.to_dict() == persona.to_dict()
        assert again == persona


def test_persona_id_must_match_its_file_name(tmp_path):
    bad = tmp_path / "wrong_name.json"
    bad.write_text(json.dumps(PERSONAS[0].to_dict()), encoding="utf-8")
    with pytest.raises(PersonaError, match="must match the file name"):
        load_persona(str(bad))


def test_persona_matrix_rejects_duplicate_ids():
    with pytest.raises(PersonaError, match="duplicate persona ids"):
        PersonaMatrix([PERSONAS[0], PERSONAS[0]])


def test_persona_matrix_feature_matrix_is_a_table_of_weights():
    table = MATRIX.feature_matrix()
    assert set(table) == {"speed", "price", "trust", "clarity", "effort"}
    assert set(table["price"]) == set(MATRIX.ids)
    assert table["price"]["price_seeker"] == round(BY_ID["price_seeker"].weight("price"), 4)


def test_known_agent_types_match_the_engine_prompts():
    from ai_engine.llm.prompts import PERSONAS as ENGINE_PERSONAS
    from ai_engine.cognitive.persona import KNOWN_AGENT_TYPES
    assert set(KNOWN_AGENT_TYPES) == set(ENGINE_PERSONAS)


def test_agent_settings_bridge_uses_the_keys_the_frontend_already_sends():
    settings = BY_ID["price_seeker"].to_agent_settings()
    assert settings["persona_id"] == "price_seeker"
    assert settings["persona_name"]
    assert "price" in settings["persona_description"]


def _valid_persona() -> dict:
    return copy.deepcopy(PERSONAS[0].to_dict())


@pytest.mark.parametrize("mutate, expected", [
    (lambda p: p.pop("name"), "name is required"),
    (lambda p: p.update(id="Price-Seeker"), "id must be lowercase"),
    (lambda p: p["weights"].update(price=-0.2), "weights.price must be a number >= 0"),
    (lambda p: p["weights"].pop("clarity"), "weights missing features: clarity"),
    (lambda p: p["weights"].update(design=0.5), "weights has unknown features: design"),
    (lambda p: p["weights"].update({k: 0 for k in p["weights"]}), "at least one positive value"),
    (lambda p: p.update(surrender_threshold=1.5), "surrender_threshold must be a number in [0, 1]"),
    (lambda p: p.update(decay=0.0), "decay must be a number in (0, 1]"),
    (lambda p: p.update(surprise=True), "unknown keys: surprise"),
    (lambda p: p["beliefs"][0].update(prior=1.0), "prior must be a number strictly between 0 and 1"),
    (lambda p: p["beliefs"][0].update(confidence=0), "confidence must be a number in (0, 1]"),
    (lambda p: p["beliefs"].append(copy.deepcopy(p["beliefs"][0])), "is duplicated"),
    (lambda p: p.update(beliefs=[]), "beliefs must be a non-empty list"),
    (lambda p: p["prior_experiences"][0].update(belief="not_a_belief"), "must name a belief of this persona"),
    (lambda p: p["belief_shifts"].update(not_a_belief={"price": 0.5}), "is not a belief of this persona"),
    (lambda p: p["belief_shifts"]["interface_clarity"].update(speed_boost=1), "unknown feature 'speed_boost'"),
    (lambda p: p["belief_shifts"]["interface_clarity"].update(clarity=9), "must be a number in [-3, 3]"),
    (lambda p: p.update(agent_type="GhostAgent"), "agent_type must be one of"),
])
def test_validator_rejects_broken_personas(mutate, expected):
    data = _valid_persona()
    mutate(data)
    errors = validate_persona(data)
    assert errors, "validator accepted a broken persona"
    assert any(expected in e for e in errors), errors


def test_validator_accepts_every_shipped_persona():
    for persona in PERSONAS:
        assert validate_persona(persona.to_dict()) == []


def test_validator_reports_every_problem_not_just_the_first():
    data = _valid_persona()
    data.pop("name")
    data["weights"]["price"] = -1
    data["surrender_threshold"] = 3
    assert len(validate_persona(data)) >= 3


# --------------------------------------------------------------------------------------------------------------
# features
# --------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("load_ms, expected", [
    (None, NEUTRAL), (0, 1.0), (600, 1.0), (2300, pytest.approx(1 - (2300 - 600) / 3400)), (4000, FLOOR),
    (9000, FLOOR),
])
def test_speed_feature_is_monotonic_and_clamped(load_ms, expected):
    page = dict(GOOD_PAGE, load_ms=load_ms)
    assert page_features(page).features.speed == expected


def test_price_feature_separates_visible_from_hidden():
    visible = page_features(GOOD_PAGE)
    assert visible.price_visible and visible.features.price > 0.9
    hidden = page_features(HIDDEN_PRICE_PAGE)
    assert hidden.price_relevant and not hidden.price_visible and hidden.features.price < 0.2
    unrelated = page_features({"url": "https://example.test/about", "title": "About", "text": "We are a small team."})
    assert not unrelated.price_relevant and 0.4 < unrelated.features.price < 0.7


def test_clarity_drops_with_unlabelled_controls_and_a_missing_title():
    good = page_features(GOOD_PAGE).features.clarity
    bad = page_features(BAD_FORM_PAGE).features.clarity
    assert bad < good - 0.3
    assert page_features({"url": "https://s.test/", "title": "", "text": "x"}).features.clarity < 0.75


def test_effort_drops_with_form_fields():
    assert page_features(BAD_FORM_PAGE).features.effort < page_features(GOOD_PAGE).features.effort


@pytest.mark.parametrize("page", [GOOD_PAGE, BAD_FORM_PAGE, HIDDEN_PRICE_PAGE, {}, {"url": ""}])
def test_every_feature_stays_inside_the_unit_interval(page):
    values = page_features(page).features.values()
    assert set(values) == {"speed", "price", "trust", "clarity", "effort"}
    for name, value in values.items():
        assert 0.0 <= value <= 1.0, (name, value)
        assert value <= CEILING


@pytest.mark.parametrize("page", [GOOD_PAGE, BAD_FORM_PAGE, {}, {"url": "https://s.test/", "load_ms": "fast"}])
def test_signals_stay_inside_the_unit_interval(page):
    signals = page_features(page).signals
    assert signals["price_visible"] in (0.0, 1.0)
    assert signals["dead_end"] in (0.0, 1.0)
    for name, value in signals.items():
        assert 0.0 <= value <= 1.0, (name, value)


def test_generic_labels_are_less_clear_than_specific_ones():
    page = page_features(GOOD_PAGE)
    vague = option_features({"id": "1", "action": "click", "kind": "link", "label": "click here"}, page)
    clear = option_features({"id": "2", "action": "click", "kind": "link", "label": "View the pricing table"}, page)
    assert vague.clarity < clear.clarity


def test_filling_a_field_costs_more_effort_than_clicking_a_link():
    page = page_features(GOOD_PAGE)
    fill = option_features({"id": "1", "action": "fill", "kind": "input", "label": "Email address"}, page)
    click = option_features({"id": "2", "action": "click", "kind": "link", "label": "Start free trial"}, page)
    assert fill.effort < click.effort


def test_following_a_pricing_link_is_worth_more_than_a_generic_link_on_a_page_without_prices():
    page = page_features(HIDDEN_PRICE_PAGE)
    pricing = option_features({"id": "1", "action": "click", "label": "See pricing"}, page)
    generic = option_features({"id": "2", "action": "click", "label": "Sign up"}, page)
    assert pricing.price > generic.price


def test_extraction_is_deterministic():
    first, second = page_features(BAD_FORM_PAGE), page_features(BAD_FORM_PAGE)
    assert first.features == second.features
    assert first.signals == second.signals


def test_unknown_values_are_neutral_not_zero():
    feats = page_features({"url": "https://s.test/", "load_ms": None}).features
    assert feats.speed == NEUTRAL


# --------------------------------------------------------------------------------------------------------------
# scoring
# --------------------------------------------------------------------------------------------------------------

def test_utility_is_the_weighted_sum_a_reader_can_redo():
    weights = {"speed": 0.2, "price": 0.4, "trust": 0.1, "clarity": 0.2, "effort": 0.1}
    features = FeatureVector(speed=0.5, price=0.5, trust=0.5, clarity=0.5, effort=0.5)
    assert utility(weights, features) == pytest.approx(0.5)
    features = FeatureVector(speed=1.0, price=0.0, trust=0.0, clarity=0.0, effort=0.0)
    assert utility(weights, features) == pytest.approx(0.2)


def test_normalize_weights_sums_to_one_and_keeps_zero_at_zero():
    out = normalize_weights({"speed": 2, "price": 2, "trust": 0, "clarity": 0, "effort": 0})
    assert sum(out.values()) == pytest.approx(1.0)
    assert out["trust"] == 0.0 and out["speed"] == pytest.approx(0.5)
    with pytest.raises(ValueError):
        normalize_weights({"speed": 0, "price": 0, "trust": 0, "clarity": 0, "effort": 0})


def test_choose_takes_the_highest_score_and_breaks_ties_by_page_order():
    options = [{"id": "a", "features": FeatureVector()}, {"id": "b", "features": FeatureVector()}]
    assert choose({"a": 0.4, "b": 0.6}, options) == ("b", 0.6)
    assert choose({"a": 0.5, "b": 0.5}, options) == ("a", 0.5)


def test_score_options_preserves_order_and_rounds():
    options = [{"id": "2", "features": FeatureVector()}, {"id": "1", "features": FeatureVector()}]
    scores = score_options(normalize_weights({"speed": 1, "price": 1, "trust": 1, "clarity": 1, "effort": 1}), options)
    assert list(scores) == ["2", "1"]
    assert scores["1"] == scores["2"] == pytest.approx(NEUTRAL)


def test_choice_probabilities_sum_to_one_and_favour_the_best_option():
    probs = choice_probabilities({"a": 0.9, "b": 0.2})
    assert sum(probs.values()) == pytest.approx(1.0, abs=1e-6)
    assert probs["a"] > probs["b"]


def test_surrender_is_strictly_below_the_threshold():
    persona = BY_ID["price_seeker"]
    assert should_surrender(persona.surrender_threshold - 0.001, persona) is True
    assert should_surrender(persona.surrender_threshold, persona) is False


def test_dominant_feature_is_the_largest_weighted_shortfall():
    weights = {"speed": 0.2, "price": 0.5, "trust": 0.1, "clarity": 0.1, "effort": 0.1}
    features = FeatureVector(speed=1.0, price=0.1, trust=1.0, clarity=1.0, effort=1.0)
    assert dominant_feature(weights, features) == "price"
    flat = FeatureVector(speed=0.2, price=0.2, trust=0.2, clarity=0.2, effort=0.2)
    assert dominant_feature(weights, flat) == "price"


def test_effective_weights_stay_normalized_and_never_invent_interest():
    base = BY_ID["clutter_lost"].weights
    out = effective_weights(base, {"interface_clarity": 0.05}, {"interface_clarity": {"clarity": -0.9}})
    assert sum(out.values()) == pytest.approx(1.0)
    assert out["clarity"] > base["clarity"]
    zero = effective_weights({"speed": 1.0, "price": 0.0, "trust": 0.0, "clarity": 0.0, "effort": 0.0},
                             {"price_transparency": 0.05},
                             {"price_transparency": {"price": -1.0}})
    assert zero["price"] == 0.0


def test_belief_shift_direction_follows_the_sign_of_the_delta():
    base = {"speed": 0.2, "price": 0.2, "trust": 0.2, "clarity": 0.2, "effort": 0.2}
    low = effective_weights(base, {"b": 0.1}, {"b": {"price": -1.0}})
    high = effective_weights(base, {"b": 0.9}, {"b": {"price": -1.0}})
    assert low["price"] > high["price"]           # negative delta: a belief that falls raises the weight
    assert low["price"] > 0.2
    up = effective_weights(base, {"b": 0.9}, {"b": {"price": 1.0}})
    assert up["price"] > 0.2


def test_gain_zero_is_the_no_belief_ablation():
    base = BY_ID["trust_guardian"].weights
    out = effective_weights(base, {"site_trustworthiness": 0.05}, {"site_trustworthiness": {"trust": -1.0}}, gain=0.0)
    assert out == pytest.approx(base)


def test_a_belief_nobody_has_an_opinion_about_shifts_nothing():
    base = BY_ID["explorer"].weights
    out = effective_weights(base, {"content_depth": 0.5}, {"content_depth": {"clarity": 0.9}})
    assert out == pytest.approx(base)


# --------------------------------------------------------------------------------------------------------------
# beliefs
# --------------------------------------------------------------------------------------------------------------

def test_log_odds_update_moves_in_the_direction_of_the_evidence():
    belief = Belief("x", prior=0.5, confidence=0.5)
    before = belief.probability
    belief.update(+1.0, 1.0)
    assert belief.probability > before
    belief.update(-2.0, 1.0)
    assert belief.probability < before


def test_confidence_resists_evidence():
    weak = Belief("x", prior=0.5, confidence=0.1)
    strong = Belief("x", prior=0.5, confidence=1.0)
    weak.update(+1.5, 1.0)
    strong.update(+1.5, 1.0)
    assert weak.probability > strong.probability > 0.5


def test_decay_pulls_the_belief_back_toward_its_prior():
    belief = Belief("x", prior=0.5, confidence=0.4, decay=0.5)
    belief.update(+2.0, 1.0)
    moved = belief.probability
    for _ in range(6):
        belief.decay_step()
    assert 0.5 < belief.probability < moved


def test_decay_of_one_never_forgets():
    belief = Belief("x", prior=0.5, confidence=0.4, decay=1.0)
    belief.update(+2.0, 1.0)
    moved = belief.probability
    belief.decay_step()
    assert belief.probability == pytest.approx(moved)


def test_prior_experience_counts_before_the_session_starts():
    persona = BY_ID["price_seeker"]
    state = BeliefState.from_persona(persona)
    belief = state.get("price_transparency")
    spec = persona.belief("price_transparency")
    assert belief.probability < spec.prior          # the bad memory pulled it down
    assert belief.n_eff > 0


def test_signal_strength_scales_the_evidence():
    weak = BeliefState({"b": Belief("b", prior=0.5, confidence=0.5)})
    strong = BeliefState({"b": Belief("b", prior=0.5, confidence=0.5)})
    rules = {"b": {"signal": (1.0, 1.0)}}
    weak.update_from_signals({"signal": 0.25}, rules)
    strong.update_from_signals({"signal": 1.0}, rules)
    assert strong.get("b").probability > weak.get("b").probability


def test_unknown_signals_and_unruled_beliefs_do_not_move():
    state = BeliefState({"b": Belief("b", prior=0.5, confidence=0.5)})
    assert state.update_from_signals({"nothing_i_know": 1.0}) == []
    assert state.get("b").probability == pytest.approx(0.5)


def test_probability_never_reaches_certainty():
    up = Belief("up", prior=0.5, confidence=0.1)
    for _ in range(200):
        up.update(4.0, 1.0)
    assert 0.95 <= up.probability <= 0.98
    down = Belief("down", prior=0.5, confidence=0.1)
    for _ in range(200):
        down.update(-4.0, 1.0)
    assert 0.02 <= down.probability <= 0.05


def test_deltas_report_before_after_and_the_signal_that_moved_them():
    persona = BY_ID["trust_guardian"]
    state = BeliefState.from_persona(persona)
    deltas = state.update_from_signals(page_features(GOOD_PAGE).signals)
    assert deltas, "a page full of trust markers should move the trust belief"
    moved = {d.belief: d for d in deltas}
    assert "site_trustworthiness" in moved
    assert moved["site_trustworthiness"].after > moved["site_trustworthiness"].before
    assert moved["site_trustworthiness"].signal == "trust_markers"


def test_belief_state_serializes():
    state = BeliefState.from_persona(BY_ID["explorer"])
    data = state.to_dict()
    assert set(data) == set(state.beliefs)
    assert json.dumps(data)


# --------------------------------------------------------------------------------------------------------------
# events
# --------------------------------------------------------------------------------------------------------------

def test_record_step_scores_every_option_and_records_the_choice():
    persona = BY_ID["explorer"]
    event = record_step("a1", persona, BeliefState.from_persona(persona), GOOD_PAGE, TWO_LINKS, step=1)
    assert set(event.option_scores) == {"1", "2"}
    assert event.chosen in event.option_scores
    assert event.chosen_utility == max(event.option_scores.values())
    assert sum(event.weights.values()) == pytest.approx(1.0)
    assert event.threshold == persona.surrender_threshold
    assert 0.0 <= event.choice_probability <= 1.0
    assert event.step == 1 and event.page_url == GOOD_PAGE["url"]


def test_a_dead_end_surrenders_for_every_persona():
    page = {"url": "https://shop.test/dead", "title": "Nothing here", "text": "Coming soon."}
    for persona in PERSONAS:
        event = record_step("a1", persona, BeliefState.from_persona(persona), page, [], step=1)
        assert event.surrendered and event.surrender_reason == "dead_end"
        assert any(f.kind == "dead_end" for f in event.frictions)


def test_a_failed_control_is_recorded_as_friction():
    persona = BY_ID["explorer"]
    event = record_step("a1", persona, BeliefState.from_persona(persona), GOOD_PAGE, TWO_LINKS,
                        action_results={"1": False})
    if event.chosen == "1":
        assert any(f.kind == "failed_action" for f in event.frictions)


def test_hidden_price_makes_only_the_price_seeker_leave():
    outcomes = {}
    for persona in PERSONAS:
        event = record_step("a1", persona, BeliefState.from_persona(persona), HIDDEN_PRICE_PAGE, TWO_LINKS)
        outcomes[persona.id] = event.surrendered
    assert outcomes["price_seeker"] is True
    assert sum(outcomes.values()) == 1, outcomes


def test_surrender_records_the_feature_that_caused_it():
    persona = BY_ID["price_seeker"]
    event = record_step("a1", persona, BeliefState.from_persona(persona), HIDDEN_PRICE_PAGE, TWO_LINKS)
    surrender = next(f for f in event.frictions if f.kind == "surrender")
    assert surrender.feature == "price"
    assert surrender.severity > 0


def test_step_event_roundtrips_through_json():
    persona = BY_ID["trust_guardian"]
    event = record_step("a1", persona, BeliefState.from_persona(persona), BAD_FORM_PAGE, TWO_LINKS)
    again = StepEvent.from_dict(json.loads(json.dumps(event.to_dict())))
    assert again.to_dict() == event.to_dict()


def test_agent_run_roundtrip_and_summary_fields():
    persona = BY_ID["price_seeker"]
    run = AgentRun("a1", persona.id)
    run.add(record_step("a1", persona, BeliefState.from_persona(persona), HIDDEN_PRICE_PAGE, TWO_LINKS, step=1))
    assert run.surrendered and run.surrender_url == HIDDEN_PRICE_PAGE["url"] and run.surrender_step == 1
    assert run.pages_visited() == [HIDDEN_PRICE_PAGE["url"]]
    again = AgentRun.from_dict(json.loads(json.dumps(run.to_dict())))
    assert again.to_dict() == run.to_dict()


def test_the_weights_react_inside_the_step_and_beliefs_decay_between_steps():
    persona = BY_ID["trust_guardian"]
    state = BeliefState.from_persona(persona)
    prior = persona.belief("site_trustworthiness").prior
    trust_at_start = state.get("site_trustworthiness").probability

    first = record_step("a1", persona, state, GOOD_PAGE, TWO_LINKS, step=1)
    trust_after_good = state.get("site_trustworthiness").probability
    assert trust_after_good > trust_at_start                      # trust markers raise the belief
    assert first.weights != persona.weights                       # ...and the weights moved before scoring
    assert first.weights["trust"] != pytest.approx(persona.weight("trust"))

    quiet = {"url": "http://shop.test/plain", "title": "Plain page", "text": "Nothing much on this page."}
    second = record_step("a1", persona, state, quiet, TWO_LINKS, step=2)
    after_quiet = state.get("site_trustworthiness").probability
    assert abs(after_quiet - prior) < abs(trust_after_good - prior)   # a page with no signals lets it decay back
    assert second.weights != first.weights
    assert second.step == 2 and first.step == 1


# --------------------------------------------------------------------------------------------------------------
# comparison
# --------------------------------------------------------------------------------------------------------------

def _dead_end_run(persona):
    run = AgentRun(f"agent_{persona.id}", persona.id)
    run.add(record_step(run.agent_id, persona, BeliefState.from_persona(persona),
                        {"url": "https://shop.test/dead", "title": "x", "text": "y"}, [], step=1))
    return run


def test_universal_when_every_persona_hits_it():
    report = compare_runs([_dead_end_run(p) for p in PERSONAS], MATRIX.ids)
    assert len(report.universal) == 1
    point = report.universal[0]
    assert point.kind == "dead_end" and point.reason == "all_personas_hit"
    assert point.share == 1.0 and len(point.personas_affected) == 5


def test_persona_specific_when_only_some_hit_it():
    runs = []
    for persona in PERSONAS:
        state = BeliefState.from_persona(persona)
        run = AgentRun(f"agent_{persona.id}", persona.id)
        run.add(record_step(run.agent_id, persona, state, HIDDEN_PRICE_PAGE, TWO_LINKS, step=1))
        runs.append(run)
    report = compare_runs(runs, MATRIX.ids)
    points = report.persona_specific
    assert len(points) == 1
    assert points[0].kind == "surrender"
    assert points[0].personas_affected == ("price_seeker",)
    assert points[0].dominant_feature == "price"
    assert points[0].reason == "subset_hit"
    assert report.count(UNIVERSAL) == 0


def test_insufficient_evidence_when_only_one_persona_reached_the_page():
    runs = [run_persona(p, {"start": "home", "pages": {
        "home": {"page": GOOD_PAGE, "options": [{"id": "1", "label": "Read our privacy policy", "next": "privacy"}]},
        "privacy": {"page": {"url": "https://shop.test/privacy", "title": "Privacy", "text": "We respect you."},
                    "options": []}}}) for p in PERSONAS[:1]]
    report = compare_runs(runs, MATRIX.ids)
    assert report.points
    assert all(p.classification == INSUFFICIENT for p in report.points)
    assert report.insufficient[0].reason == "single_persona_reached"


def test_partial_coverage_is_not_reported_as_universal():
    runs = [_dead_end_run(p) for p in PERSONAS[:2]]          # two of five personas ran at all
    report = compare_runs(runs, MATRIX.ids)
    assert report.count(UNIVERSAL) == 0
    assert report.points[0].classification == INSUFFICIENT
    assert report.points[0].reason == "incomplete_coverage"


def test_surrender_map_and_abandonment_agreement():
    runs = [_dead_end_run(p) for p in PERSONAS]
    predicted = surrender_points(runs)
    assert set(predicted) == set(MATRIX.ids)
    truth = {p.id: "https://shop.test/dead/" for p in PERSONAS}          # trailing slash must not matter
    result = abandonment_agreement(predicted, truth)
    assert result["compared"] == 5 and result["matched"] == 5 and result["agreement"] == 1.0
    miss = abandonment_agreement(predicted, {"price_seeker": "https://shop.test/elsewhere"})
    assert miss["misses"][0]["persona_id"] == "price_seeker" and miss["agreement"] == 0.0
    assert abandonment_agreement(predicted, {"nobody": "https://shop.test/x"})["agreement"] == 0.0


def test_page_key_ignores_fragment_case_and_trailing_slash():
    assert page_key("HTTPS://Shop.test/pricing/") == page_key("https://shop.test/pricing#top")
    assert page_key("https://shop.test/a?x=1") != page_key("https://shop.test/a")
    assert page_key("") == ""


def test_report_roundtrips_and_summarizes_per_persona():
    runs = [_dead_end_run(p) for p in PERSONAS]
    report = compare_runs(runs, MATRIX.ids)
    again = ComparisonReport.from_dict(json.loads(json.dumps(report.to_dict())))
    assert again.to_dict() == report.to_dict()
    assert len(report.for_persona("price_seeker")) == 1
    assert report.feature_counts()["clarity"] + report.feature_counts()["price"] >= 0
    assert report.headline_lines() and "dead_end" in report.headline_lines()[0]


# --------------------------------------------------------------------------------------------------------------
# the whole loop on a scripted site
# --------------------------------------------------------------------------------------------------------------

SITE = {
    "start": "home",
    "pages": {
        "home": {
            "page": {"url": "https://shop.test/", "title": "Shop - simple plans", "headings": 2, "load_ms": 600,
                     "text": "Pro plan $29 per month. Read our privacy policy and terms. Contact support."},
            "options": [{"id": "1", "label": "View pricing", "next": "pricing"},
                        {"id": "2", "label": "Read our privacy policy", "next": "privacy"},
                        {"id": "3", "label": "About the team", "next": "about"}],
        },
        "pricing": {
            "page": {"url": "https://shop.test/pricing", "title": "Pricing", "headings": 3, "load_ms": 800,
                     "text": "Pro $29 per month, Team $99 per month. Privacy policy. Contact support."},
            "options": [{"id": "1", "label": "Start free trial", "next": "signup"},
                        {"id": "2", "label": "Contact sales", "next": "contact"}],
        },
        "signup": {
            "page": BAD_FORM_PAGE,
            "options": [{"id": "1", "label": "Create account", "next": "done"},
                        {"id": "2", "label": "Cancel"}],
        },
        "contact": {
            "page": {"url": "https://shop.test/contact", "title": "Contact sales", "headings": 1, "load_ms": 700,
                     "text": "Contact sales. Our team replies within a day. Privacy policy."},
            "options": [{"id": "1", "label": "Back to the pricing page", "next": "pricing"}],
        },
        "privacy": {
            "page": {"url": "https://shop.test/privacy", "title": "Privacy policy", "headings": 2, "load_ms": 500,
                     "text": "Privacy policy. We keep your data safe and we contact you only when needed."},
            "options": [],
        },
        "about": {
            "page": {"url": "https://shop.test/about", "title": "About us", "headings": 2, "load_ms": 600,
                     "text": "About us. A small team. Privacy policy. Contact us any time."},
            "options": [{"id": "1", "label": "Read our privacy policy", "next": "privacy"},
                        {"id": "2", "label": "See the pricing page", "next": "pricing"}],
        },
        "done": {
            "page": {"url": "https://shop.test/done", "title": "Welcome", "headings": 1, "load_ms": 500,
                     "text": "Welcome aboard. Privacy policy. Contact support."},
            "options": [],
        },
    },
}


def test_the_scripted_site_produces_a_universal_finding_with_different_causes():
    runs = [run_persona(p, SITE) for p in PERSONAS]
    report = compare_runs(runs, MATRIX.ids)

    # every persona walks the same site and stops on the same page
    assert all(run.surrender_url.endswith("/signup") for run in runs), [r.surrender_url for r in runs]
    signup = [p for p in report.points if p.page_url.endswith("/signup")]
    assert len(signup) == 1, report.headline_lines()
    point = signup[0]
    assert point.classification == UNIVERSAL and point.reason == "all_personas_hit"
    assert point.personas_affected == tuple(sorted(MATRIX.ids))

    # the same page breaks everyone, but not for the same reason - and the report says so
    assert len(set(point.features.values())) >= 3, point.features
    assert point.dominant_feature == "" and len(point.feature_split) >= 3
    assert "mixed" in report.headline_lines()[0]

    # and the abandonment metric the experiment reports is computable from the runs
    truth = {p.id: "https://shop.test/signup" for p in PERSONAS}
    assert abandonment_agreement(report.surrender_map, truth)["agreement"] == 1.0


def test_the_scripted_site_is_deterministic():
    first = compare_runs([run_persona(p, SITE) for p in PERSONAS], MATRIX.ids).to_dict()
    second = compare_runs([run_persona(p, SITE) for p in PERSONAS], MATRIX.ids).to_dict()
    assert first == second


def test_every_persona_finishes_or_leaves_within_the_step_budget():
    for persona in PERSONAS:
        run = run_persona(persona, SITE)
        assert 1 <= run.steps <= 8
        assert run.events[-1].surrendered or run.events[-1].chosen
