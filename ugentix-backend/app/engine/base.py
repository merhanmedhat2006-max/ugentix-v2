"""Contract between the backend and the AI Engine (INTERFACES.md section 1.3-B).

The AI Engine is owned by another part of the team. The backend only depends on this small interface, so a real
engine (Playwright + agents) sits behind this contract, so the API layer never talks to a browser directly: implement `SimulationEngine`
and select it in `app/engine/__init__.py`.
"""
from typing import Callable, Protocol


class EventSink(Protocol):
    """Where an engine reports what happens. Every method must be cheap and thread-safe to call."""

    def agent_status(self, agent_id: str, status: str) -> None:
        """status: waiting | active | finished | stopped"""

    def action(self, agent_id: str, action_type: str, description: str, page_url: str,
               result: str, error_info: dict | None = None) -> None:
        """Records an Agent Action (2.3) and the matching Journey Step (2.4)."""

    def issue(self, issue_type: str, description: str, severity: str, page_url: str, related_agent: str | None,
              code: str = "", params: dict | None = None, recommendation: str | None = None,
              evidence: list[dict] | None = None) -> str:
        """Records a Detected Issue (2.5). Returns the issue_id.

        ``code`` is the stable defect code and ``params`` the values its sentence needs, so any screen can say the
        finding in the reader's own language instead of showing the English sentence.
        """

    def metric(self, metric_name: str, metric_value: float, unit: str) -> None:
        """Records a Performance Metric (2.6)."""

    def feedback(self, agent_id: str, feedback_type: str, description: str,
                 related_issue_ids: list[str] | None = None, recommendation: str | None = None) -> None:
        """Records Agent Feedback (2.7)."""


    def report(self, summary: dict) -> None:
        """Optional: the Report Generator's summary (health score, issues by severity, recommendations, notes)."""

    def issue_attribution(self, issue_id: str, agents: list[str]) -> None:
        """Optional: another agent hit an issue that is already recorded. Engines call it only when it exists."""


class SimulationEngine(Protocol):
    name: str

    def run(self, config: dict, sink: EventSink, should_stop: Callable[[], bool]) -> None:
        """Runs one simulation. `config` is a Test Configuration (2.1) as a dict. Must return promptly once
        `should_stop()` is true. Raising an exception marks the simulation as failed."""
