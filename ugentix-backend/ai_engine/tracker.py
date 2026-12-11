"""Journey Tracker: receives one event per agent action (INTERFACES.md 1.3-D) and forwards it to the backend sink."""
from .models import Step


class JourneyTracker:
    def __init__(self, sink):
        self.sink = sink
        self.steps: list[Step] = []

    def record(self, agent_id: str, action_type: str, description: str, page_url: str, ok: bool,
               error_code: str | None = None, message: str | None = None, **meta) -> Step:
        step = Step(agent_id, action_type, description, page_url, ok, error_code, message, meta)
        self.steps.append(step)
        err = {"error_code": error_code or "ACTION_FAILED", "message": message or description} if not ok else None
        self.sink.action(agent_id, action_type, description, page_url, "success" if ok else "failure", err)
        return step

    def for_agent(self, agent_id: str) -> list[Step]:
        return [s for s in self.steps if s.agent_id == agent_id]
