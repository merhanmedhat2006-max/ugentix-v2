# Wiring the cognitive, graph and optimizer packages into a real run

**الخلاصة:** التشغيل بقى بيمشي على الـpersonas: الموديل بيقترح كام اختيار ويدي كل واحد تقييم، والـpersona هي اللي
بتختار بالحساب وبتسجّل قرارها، وبتنسحب لو مفيش حاجة تستاهل. الريبورت بقى فيه قسم بيقول المشكلة دي لمين، وكل
مشكلة بقى عليها اسم كل الأجنتس اللي شافوها مش أول واحد بس. الاختبارات كلها عدّت: ٣٤٦ passed و٤ skipped.

This note is for whoever reviews the change. It says what moved, what to check, and what was deliberately left out.

## What changed, in one paragraph

Each agent still makes **one model call per step**. That call now returns a few candidate actions, each rated by the
model, plus the page review (so the separate review call is gone: the same call count, more information). The
persona that represents the agent then does the choosing: it updates its beliefs from what the page showed, shifts
its weights, scores every option with a weighted sum, picks the best, records the whole thing as a step event, and
gives up if the best option on the page is worth less than its own threshold. At the end of the run the engine builds
a behaviour graph from the steps, classifies every friction as universal / persona-specific / insufficient-evidence,
and solves a small "what to fix first" problem under an effort budget. All of it lands in the report.

## The five things worth checking

1. **The persona really decides, not the model.** In `ai_engine/agents/base.py`, `choose_with_persona` takes the
   model's options, hands them to `CognitiveAgent.choose`, and executes whatever comes back. The model's rating only
   narrows the field: options rated more than `RATING_BAND` (0.15) below the model's own best are dropped, then the
   persona's arithmetic picks among what is left. Look at a step event in `agent_events`: `option_scores` shows every
   score, `chosen` shows the winner, `weights` shows the arithmetic that produced them.

2. **The surrender rule is the interesting behaviour.** A persona leaves when the best option on a page scores below
   its threshold. Two guard rails keep that honest: it cannot surrender before `SURRENDER_MIN_STEPS` (3) steps, and
   the surrender is recorded as a step event with the score and the bar in it. In the sample-site run the impatient
   persona gives up on the home page at step 3; the others do not. That is the paper's claim in one line, and it is
   worth checking that it is the persona's threshold doing it, not a fixed rule.

3. **Attribution.** The old de-duplication kept the first agent's name and dropped everyone else's
   (`detector.py:50`). Now `IssueDetector.analyze_all` returns the new findings *and* every finding the agent
   touched: a defect a second agent hits adds that agent to `Finding.agents` and updates the existing issue row
   (`related_agents`) instead of creating a second row. Check `Issue.related_agents` in the database and
   `summary["issues_by_agent"]` in the report.

4. **The comparison section.** `summary["persona_comparison"]` holds the classification counts, one headline line per
   friction point ("page | kind (cause) -> persona_specific: 1/4 [price_seeker]"), the surrender map, and the
   feature that hurt most. `insufficient_evidence` is the honest bucket: one persona reached the page, or not every
   persona did. If a page shows up there, the run did not have enough personas on it to make a claim.

5. **Nothing new can fail a run.** The graph, the comparison and the plan are each built in their own try/except; a
   failure becomes a note in the report and the simulation still completes. Persona loading is the same: if the
   persona files are missing, the engine falls back to the model's own pick, exactly as before.

## The database

Three columns, added the same way the project already adds columns (`app/database.py`, `ADDED_COLUMNS`, run at
startup, idempotent, no migration framework):

| table | column | what it holds |
| --- | --- | --- |
| `simulations` | `agent_events` | one row per cognitive step: option scores, the choice, belief deltas, frictions |
| `simulations` | `persona_comparison` | the same comparison that is in `summary.persona_comparison` |
| `issues` | `related_agents` | every agent that hit the issue, not only the first |

`GET /api/reports/{id}` now also returns `agent_events`. `ser_issue` returns `related_agents` when it is set.

## Tests

`python -m pytest tests/ -q` → **346 passed, 4 skipped** (78 s). The four skips need optional packages that are not
installed here: networkx (one graph test), OR-Tools (the solver's cross-check) and sentence-transformers (the two
neural embedding tests).

New: `tests/test_cognitive_wiring.py` (23 tests, no browser) covers persona choice, scoring, the rating band, the
surrender guard, the decider's new reply shape, attribution, the report sections and the migration. The browser
suites (`test_engine.py`, `test_llm.py`) now run through the new seam and still pass unchanged.

## One change outside the brief, and why

`ai_engine/llm/client.py`: the call budget now counts **attempts**, not only answered calls, and a refused connection
is no longer retried. Before this, a run pointed at a dead endpoint retried every step for minutes
(`test_agent_falls_back_when_every_call_fails` took over four minutes; the Phase 0 audit killed it at 100 s). With the
fix that test takes about a second and the whole suite finishes in under two minutes. The behaviour it tests is
unchanged: failures are still counted, the run still falls back to rules, and the note still says so.

## What is not wired yet

- **The semantic/evidence package** (`ai_engine/semantic/`) is in the tree, unchanged, but nothing calls it. Attaching
  evidence to issues is the next increment: the issue endpoint still returns a hardcoded empty evidence list
  (`routers/reports.py:60`).
- **The rule-based path** does not go through the personas. There is no model proposing options there, so there is
  nothing to score; the rule agents behave exactly as before. A run with no API key therefore produces an empty
  comparison section, which the report shows as empty rather than pretending otherwise.
- **The graph is rebuilt per run** and not yet stored or compared between runs. `ai_engine/graph/snapshot.py` has the
  snapshot/diff machinery for that; it needs a table and a UI to be worth anything.
- **The Windows build**: the persona JSON files are data, not Python, so `--collect-data ai_engine` was added to
  `.github/workflows/windows-portable.yml`. The workflow itself was not run here (no Windows runner), so that line is
  the one thing to watch on the next release.
