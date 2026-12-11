"""A test-only engine for API tests: it emits the same sink events a real run does, without a browser.

This is not a demo mode. Nothing under ``app/`` imports it, ``ENGINE_MODE`` cannot select it, and the shipped
backend has no engine other than the real one. Tests that need to exercise the API's plumbing (submit, poll,
report, notifications, permissions) patch ``app.services.runner.get_engine`` to return this, so the API is tested
without pretending the product produced those results.
"""
from __future__ import annotations


class StubEngine:
    name = "stub"

    def __init__(self, step_delay: float = 0.0):
        self.step_delay = step_delay

    def run(self, config, sink, should_stop) -> None:
        agents = [a for a in config.get("selected_agents", []) if a.get("enabled", True)]
        target = str(config.get("target_url") or "")
        contact = target.rstrip("/") + "/contact"
        for agent in agents:
            if should_stop():
                sink.agent_status(agent["agent_id"], "stopped")
                continue
            sink.agent_status(agent["agent_id"], "active")
            sink.action(agent["agent_id"], "navigation", f"Opened {target}", target, "success")
            sink.action(agent["agent_id"], "click", "Clicked the contact link", contact, "success")
            sink.agent_status(agent["agent_id"], "finished")
        owner = agents[0]["agent_id"] if agents else None
        sink.issue("missing_label", "Two links on the home page have no accessible name.", "high", target, owner)
        sink.issue("broken_link", "The footer link leads to a 404.", "medium", contact, owner)
        sink.metric("page_load_time", 812.0, "ms")
        sink.metric("success_rate", 1.0, "ratio")
        for agent in agents:
            sink.feedback(agent["agent_id"], "positive", "The contact page was easy to find.")
        sink.report({"health_score": 61, "issues_by_severity": {"high": 1, "medium": 1, "low": 0},
                     "notes": ["Test double: this run exercised the API, not a browser."],
                     "llm": {"mode": "rule_based", "provider": "", "model": "", "reason": "test double"}})
