# Cognitive persona layer

A virtual user here is a **structure the code computes with**, not a paragraph an LLM is asked to imitate. This
package is the pure-function core of that idea: given a page and the options on it, it produces a decision, the
numbers behind the decision, and the evidence a report needs to say *which kind of user* a problem belongs to.

Nothing in this package imports the browser, the model or the database. That is deliberate: the claim the research
rests on ("this friction is specific to this segment") has to be reproducible from stored numbers before anyone
believes it.

```
ai_engine/cognitive/
    persona.py           Persona, PersonaMatrix, validation, loading, prompt bridge
    persona.schema.json  the same rules as JSON Schema, for reviewers and for the frontend
    personas/*.json      five personas: weights, threshold, beliefs, prior experience
    features.py          page/option -> five satisfaction values in [0,1] + raw signals
    scoring.py           weighted linear utility, choice rule, surrender rule, belief-driven weight shift
    beliefs.py           Bayesian belief update (Beta-Binomial in log-odds), decay, confidence
    events.py            StepEvent / Friction / AgentRun and the per-step transaction
    comparison.py        universal vs persona-specific classification, surrender map, agreement metric
tests/test_cognitive.py  91 tests, no browser and no model needed
```

## The five features

| feature | 1.0 means | 0.0 means |
| --- | --- | --- |
| `speed` | the page or action is fast | it is slow enough to lose people |
| `price` | the money is visible where it is needed | a price page that hides the number |
| `trust` | the signals a cautious visitor looks for are there | nothing to judge the site by |
| `clarity` | the page and the control say what they do | unlabelled controls, no title, no structure |
| `effort` | acting costs one click | it costs fields, guesses and typing |

Values always live in `[0.02, 1.0]`, so a weighted utility is always in `[0, 1]` and `0.42` means the same thing for
every persona.

## The decision

```
utility(option) = Σ_features  w[feature] * v[option][feature]        (Σ w = 1)
chosen          = argmax utility                                     (ties: first option on the page)
surrender       = best utility < persona.surrender_threshold
```

The persona's weights are not fixed during a run. Before scoring a page, each belief pulls the weights it is
associated with:

```
shift[f]  = Σ_b (2 * p_b - 1) * delta[b][f]
w'[f]     = w[f] * exp(gain * shift[f])   then renormalized
```

`p_b` is the belief's current probability, so a belief sitting at 0.5 moves nothing. `delta` is signed: **positive**
means "more weight when this belief is high", **negative** means "more weight when this belief falls". The price
seeker's `price_transparency -> price` shift is negative, which is the behaviour that matters: when the site hides a
price, her attention to price *rises*, and the next page is judged harder.

## The beliefs

Beta-Binomial posterior, reported in log-odds:

```
prior       a0 = p0 * n0,  b0 = (1 - p0) * n0        n0 = confidence * 10
observation a  = a0 + Σ w_i * sigmoid(log_lr_i),  b = b0 + Σ w_i * (1 - sigmoid(log_lr_i))
posterior   p  = a / (a + b),   L = log(a / b)
decay       s *= λ, f *= λ   each step (the prior never decays)
```

* **Confidence** is the number of pseudo-observations behind the prior, so a confident belief moves less on the same
  page. That is what makes "initial beliefs with a confidence" a measurable quantity rather than a word.
* **Prior experience** is evidence that counts before the session starts: a persona whose last shop hid its prices
  begins the run already doubtful.
* **Decay** pulls the belief back toward its prior when pages stop confirming it.

The textbook `L += log_lr` update has no place for confidence, and mixing it with a shrinkage term makes the
posterior fall when evidence rises. Counting pseudo-observations has neither problem and is still strictly Bayesian.
`tests/test_cognitive.py` pins both properties (monotone in the evidence, resistant to it in proportion to
confidence).

`EVIDENCE_RULES` in `beliefs.py` is the only place that decides what a measurement *means*: `price_expected_missing`
contradicts `price_transparency` at -1.45 log-odds, `trust_markers` supports `site_trustworthiness` at +0.85, and so
on. A belief with no rule simply does not move.

## The event, and the order inside it

`record_step` is the whole transaction, in this order, because the order is the argument:

1. decay old evidence,
2. read the page's signals (beliefs move),
3. shift the weights (attention follows belief),
4. score every option (plain arithmetic),
5. choose, then decide whether to stay.

A `StepEvent` records the scores of every option, the one taken, every belief delta with the signal that caused it,
the effective weights, the friction it hit and whether it gave up. It round-trips through JSON, which is what the
next PR needs for its two database columns.

Friction kinds: `dead_end`, `surrender`, `low_utility` (inside a band above the threshold), `failed_action` (the
browser reported the control did nothing), `belief_drop` (a belief moved by 0.25 or more in one step).

Each friction carries the **feature that hurt most**: the largest weighted shortfall `w[f] * (1 - v[f])`. That is
what turns "the page is bad" into "the page is bad for someone who cares about price".

## The classification

`compare_runs` groups every friction by page and kind and classifies it against the persona matrix:

| classification | when |
| --- | --- |
| `universal` | every persona in the run reached the page and every one of them hit it |
| `persona_specific` | some of the personas that reached the page hit it, not all |
| `insufficient_evidence` | one persona reached the page, or not every persona did |

The third class is the one that keeps the report honest: with a single agent on a page, a persona-specific finding
and a universal one look identical, and this module refuses to guess between them.

A point's `dominant_feature` is set only when one feature has a **strict majority** of the affected personas.
Otherwise `feature_split` carries the spread and the headline says `mixed`, because "everyone broke here" and
"everyone broke here for the same reason" are different findings.

`abandonment_agreement(predicted, truth)` is the experiment's headline metric: how often each persona left the page
where the real user in the same segment left.

## The five personas

| id | who | heaviest weights | threshold |
| --- | --- | --- | --- |
| `price_seeker` | urgent, wants the number now | price 0.46, speed 0.22 | 0.60 |
| `trust_guardian` | will not hand over data without proof | trust 0.50 | 0.58 |
| `clutter_lost` | overloaded by too many doors | clarity 0.55 | 0.62 |
| `keyboard_user` | keyboard and screen reader only | effort 0.42, clarity 0.30 | 0.60 |
| `explorer` | patient, wants the whole product | clarity 0.25, price 0.20 | 0.50 |

The explorer is the control case on purpose: the lowest threshold and the most even weights, so a finding that only
the explorer hits is a finding about curiosity, not about the site.

## Running it

```python
from ai_engine.cognitive import BeliefState, compare_runs, load_personas, record_step, AgentRun

persona = load_personas().get("price_seeker")
state = BeliefState.from_persona(persona)
event = record_step("agent_1", persona, state, page, options, step=1)
event.chosen, event.surrendered, event.weights
```

`page` is a dict of the facts the browser already collects (`url`, `title`, `text`, `links`, `buttons`, `inputs`,
`headings`, `load_ms`, `unnamed_controls`, `unlabeled_inputs`, ...). `options` is a list of
`{"id", "action"|"kind", "label"}`; features are computed from the page unless you pass them.

Tests: `python -m pytest tests/test_cognitive.py -q` from `ugentix-backend`.

## What this package does not do yet

It does not touch the engine. `ai_engine/engine.py`, `agents/base.py` and `llm/decider.py` still build a persona from
a prompt paragraph. The next increment wires this in:

* the LLM keeps proposing the candidate options (it is good at reading a page),
* `scoring.py` decides between them and logs why,
* `StepEvent.to_dict()` goes into two new columns (the per-step decision log and the persona version),
* `comparison.py` supplies the report section that says which persona a problem belongs to,
* the frontend persona matrix reads `PersonaMatrix.feature_matrix()`.

`Persona.to_agent_settings()` already emits the two keys the frontend sends today (`persona_name`,
`persona_description`), so the wiring can start without a migration.

## Mapping to the course tools

| course tool | where it lives |
| --- | --- |
| vectors and similarity | feature vectors in `features.py`; option/page comparison is a distance in that space |
| logic and knowledge base | `EVIDENCE_RULES` and the persona schema: explicit, checkable rules rather than model intuition |
| Bayesian updating | `beliefs.py`, with confidence as prior strength and decay as forgetting |
| linear decision model | `scoring.py`, weighted utility with an explicit threshold |
| neural networks | not here: this increment is the interpretable baseline a learned model would have to beat |
| attention | `effective_weights`: belief-driven reweighting of what the agent looks at |
