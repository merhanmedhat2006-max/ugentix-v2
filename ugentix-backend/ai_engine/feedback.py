"""Feedback generation (Agent Feedback 2.7): readable summaries written from each agent's point of view."""
from .detector import RECOMMENDATIONS, Finding

PERSONA = {
    "ExplorerAgent": "I explored the site by following its navigation",
    "GoalOrientedAgent": "I tried to complete the goals I was given",
    "FrustratedAgent": "I used the site like an impatient visitor",
    "AccessibilityAgent": "I used the keyboard and checked labels and names",
}


def agent_feedback(agent_type: str, steps, findings: list[tuple[str, Finding]], pages: int):
    """Returns [(feedback_type, text, related_issue_ids, recommendation)]. `findings` pairs are (issue_id, Finding)."""
    total, ok = len(steps), sum(1 for s in steps if s.ok)
    head = f"{PERSONA.get(agent_type, agent_type)}. {total} action(s) on {pages} page(s), {ok} succeeded."
    if not findings:
        return [("summary", head + " I did not run into problems.", [], None)]
    by_sev = {s: sum(1 for _, f in findings if f.severity == s) for s in ("high", "medium", "low")}
    out = [("issue_summary", head + f" I found {len(findings)} issue(s): {by_sev['high']} high, {by_sev['medium']} medium, {by_sev['low']} low.",
            [i for i, _ in findings], findings[0][1].recommendation or RECOMMENDATIONS.get(findings[0][1].issue_type))]
    for iid, f in findings[:6]:
        out.append(("issue", f.description, [iid], f.recommendation or RECOMMENDATIONS.get(f.issue_type)))
    return out
