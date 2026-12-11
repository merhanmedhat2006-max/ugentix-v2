"""A deterministic stub model for tests: no network, no key, and no way to reach it from the application.

It answers the same JSON contracts the prompts ask for, using simple rules over the structured payload, so the
whole LLM path (agent decisions, page review, analysis, feedback, report) can be exercised end to end in CI.

It is deliberately *not* a provider the engine can select: it is not in ``PROVIDER_CLASSES``, no environment
variable names it, and the only way in is the explicit ``manager=`` argument below, which tests pass by hand.
"""
from __future__ import annotations

import json

from ai_engine.llm.client import LLMClient, LLMConfig
from ai_engine.llm.manager import FailoverSettings, HealthRegistry, ProviderManager
from ai_engine.llm.providers import BaseProvider, ModelRequest, ModelResponse, ProviderConfig, Usage
from ai_engine.llm.capabilities import Capabilities

STOPWORDS = {"the", "a", "an", "to", "of", "for", "on", "and", "my", "me", "find", "locate", "open", "go", "visit",
             "page", "that", "is", "it", "with", "in", "at", "try", "check"}


def _decide(req: dict) -> dict:
    action = _pick(req)
    findings = _page_review({"page": req.get("page") or {}}).get("findings", [])
    thought = str(action.get("thought") or "")
    if action.get("action") == "finish":
        return {"finish": {"success": bool(action.get("success", True)), "reason": action.get("reason", "")},
                "thought": thought, "findings": findings}
    return {"options": [{**action, "rating": _rating(req, action)}], "findings": findings, "thought": thought}


def _rating(req: dict, action: dict) -> float:
    goal = str(req.get("goal") or "").lower()
    kws = [k.lower() for k in (req.get("goal_keywords") or [])] or [w for w in goal.split() if w not in STOPWORDS]
    element = next((e for e in (req.get("elements") or []) if e.get("id") == action.get("target")), {})
    hay = f"{element.get('text', '')} {element.get('href', '')}".lower()
    return 0.85 if kws and any(k in hay for k in kws) else 0.6


def _pick(req: dict) -> dict:
    agent = req.get("agent", "")
    elements = req.get("elements") or []
    step = int(req.get("step") or 0)
    visited = set(req.get("visited_pages") or [])
    goal = (req.get("goal") or "").lower()
    kws = [k.lower() for k in (req.get("goal_keywords") or [])] or \
        [w for w in goal.split() if w not in STOPWORDS and len(w) > 3]
    controls = [e for e in elements if e.get("kind") in ("link", "button") and not e.get("disabled")]
    if agent == "FrustratedAgent":
        if step >= 4 or not controls:
            return {"action": "finish", "success": False, "reason": "This site is wasting my time, I am leaving.",
                    "thought": "Nothing here responds properly."}
        return {"action": "click", "target": controls[0]["id"], "thought": "Clicking the first thing I see."}
    if agent == "AccessibilityAgent":
        return {"action": "tab", "thought": "Checking where the keyboard focus lands."}
    if agent == "GoalOrientedAgent":
        for e in elements:
            hay = f"{e.get('text', '')} {e.get('href', '')}".lower()
            if any(k in hay for k in kws):
                return {"action": "click", "target": e["id"], "thought": "That looks like the page my goal needs."}
        return {"action": "finish", "success": False, "reason": "I could not find anything related to my goal.",
                "thought": "No link matches what I need."}
    for e in elements:
        if e.get("kind") == "link" and e.get("href") and e["href"] not in visited and not e.get("risky"):
            return {"action": "click", "target": e["id"], "thought": "A page I have not seen yet."}
    for e in controls:
        if not e.get("risky"):
            return {"action": "click", "target": e["id"], "thought": "Trying the remaining control."}
    return {"action": "finish", "success": True, "reason": "No unseen pages left.", "thought": "Nothing left to explore."}


def _page_review(req: dict) -> dict:
    page = req.get("page") or {}
    findings = []
    if page.get("unnamed_controls"):
        findings.append({"issue_type": "missing_label", "severity": "high",
                         "text": "Links or buttons on this page have no accessible name, so a screen-reader user "
                                 "cannot tell what they do."})
    elif page.get("images_missing_alt"):
        findings.append({"issue_type": "missing_label", "severity": "medium",
                         "text": "Some images have no text alternative, so their content is lost for screen-reader users."})
    return {"findings": findings[:4]}


def _analyze(req: dict) -> dict:
    out = []
    for it in req.get("issues") or []:
        desc = str(it.get("description") or "")
        sev = it.get("severity") or "medium"
        if "could not" in desc.lower() or "did not" in desc.lower():
            sev = "high"
        out.append({"index": it.get("index"), "severity": sev, "description": f"AI review: {desc}"[:400],
                    "recommendation": f"Fix the {it.get('issue_type', 'reported')} problem on "
                                      f"{it.get('page_url', 'this page')}."})
    return {"issues": out}


def _feedback(req: dict) -> dict:
    return {"messages": [{"index": m.get("index"), "text": f"AI: {str(m.get('text') or '')}"[:400]}
                         for m in req.get("messages") or []]}


def _report(req: dict) -> dict:
    issues = req.get("issues") or []
    counts = req.get("counts") or {}
    site = req.get("site") or "the site"
    top = [{"issue_id": i.get("issue_id"), "title": i.get("issue_type", "issue"),
            "why": str(i.get("description", ""))[:160], "fix": f"Fix the {i.get('issue_type', 'reported')} problem."}
           for i in issues[:3] if i.get("issue_id")]
    return {"executive_summary": (f"AI report for {site}: {counts.get('issues', len(issues))} issue(s) found, "
                                  f"{counts.get('high', 0)} of high severity, across {counts.get('pages', 0)} page(s)."),
            "site_overview": f"The visited pages suggest this is {site}.",
            "top_priorities": top,
            "notes": ["Stub model used: these texts come from the test double, not from a real model."]}


def _goals(req: dict) -> dict:
    out = []
    for g in req.get("goals") or []:
        words = [w.strip(".,!?").lower() for w in str(g).split()]
        out.append({"goal": g, "intent": f"Reach: {g}",
                    "keywords": [w for w in words if w not in STOPWORDS and len(w) > 2][:6]})
    return {"goals": out}


def stub_complete(system: str, user: str) -> tuple[str, dict]:
    try:
        req = json.loads(user)
    except (ValueError, TypeError):
        req = {}
    handler = {"decide": _decide, "page_review": _page_review, "analyze_issues": _analyze,
               "agent_feedback": _feedback, "report_summary": _report, "goal_plan": _goals}.get(req.get("task", ""))
    return json.dumps(handler(req) if handler else {}), {}


class StubProvider(BaseProvider):
    """A provider-shaped test double: same interface as a real adapter, no network."""

    name = "stub"
    requires_key = False
    capabilities = Capabilities(text=True, structured_json=True)

    def _complete(self, request: ModelRequest) -> ModelResponse:
        text, usage = stub_complete(request.system, request.user)
        return ModelResponse(text=text, provider=self.name, model=self.cfg.model or "stub-1",
                             usage=Usage(int(usage.get("prompt_tokens") or 0),
                                         int(usage.get("completion_tokens") or 0)),
                             raw_meta={"stub": True})


STUB_CONFIG = LLMConfig(mode="auto", provider="stub", model="stub-1", api_key="test-only", max_calls=400)


def stub_manager(registry: HealthRegistry | None = None) -> ProviderManager:
    # A provider with no key is not "available" to the manager (correctly), so the double carries a fake one.
    provider = StubProvider(ProviderConfig(name="stub", model="stub-1", api_key="test-only-key"))
    return ProviderManager([provider], FailoverSettings(primary="stub", fallback=""),
                           registry=registry or HealthRegistry())


def stub_client(config: LLMConfig | None = None) -> LLMClient:
    return LLMClient(config or STUB_CONFIG, manager=stub_manager())


def stub_client_factory(config: LLMConfig | None = None) -> LLMClient:
    """Drop-in for ``LLMClient`` in engine tests: same signature, a stub model behind it.

    The engine builds its own config from the environment, which has no key in a test run. The double stands in
    for a provider that *is* configured, so the stub config is used whenever the given one could not call a model.
    """
    chosen = config if config is not None and config.ready else STUB_CONFIG
    return LLMClient(chosen, manager=stub_manager())
