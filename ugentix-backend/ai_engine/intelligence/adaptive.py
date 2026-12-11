"""Choosing the next action from what the run has seen so far.

The policy is a scoring rule, not a trained model: every candidate action is valued from the observed state (which
pages are reachable and untried, how much defect evidence sits on each, how much budget is left), and the decision
carries the factors that produced it. Nothing is fitted to data, so the same state always gives the same choice.
"""
from __future__ import annotations

from typing import Any, Sequence

ACTIONS = ("explore", "verify", "broaden", "stop")
MINUTES_PER_ACTION = 0.6
VERIFY_MINUTES = 1.2


def _risk_by_page(findings: Sequence[dict]) -> dict[str, float]:
    weight = {"high": 8.0, "medium": 4.0, "low": 1.0}
    out: dict[str, float] = {}
    for f in findings or []:
        points = weight.get(str(f.get("severity")), 4.0)
        for page in f.get("affected_pages") or [f.get("page_url")]:
            if page:
                out[str(page)] = out.get(str(page), 0.0) + points
    return out


def decide(coverage: dict, findings: Sequence[dict] = (), budget_left_minutes: float = 10.0,
           visited: Sequence[str] = (), max_steps: int = 4) -> dict[str, Any]:
    """Rank the next actions and return the ones worth taking, with the reason for each."""
    risk = _risk_by_page(findings)
    unvisited = list((coverage or {}).get("unvisited_reachable") or [])
    seen = set(visited)
    decisions: list[dict] = []
    budget = float(budget_left_minutes)
    taken: list[str] = []

    if budget < MINUTES_PER_ACTION:
        decisions.append({"step": 1, "action": "stop", "target": "",
                          "reason": f"only {budget:.1f} minutes of budget left: not enough for another action",
                          "cost_minutes": 0.0})

    for step in range(max_steps):
        if budget < MINUTES_PER_ACTION:
            break
        options: list[dict] = []
        for row in unvisited:
            page = str(row.get("node") or "")
            if not page or page in seen or page in taken:
                continue
            hops = float(row.get("hops") or 1)
            page_risk = risk.get(page, 0.0)
            score = (1.0 + page_risk) / hops
            options.append({"action": "explore", "target": page, "score": round(score, 4),
                            "factors": {"risk": page_risk, "hops": hops},
                            "reason": (f"unvisited page {hops:.0f} hop(s) from the entry"
                                       + (f" with {int(page_risk)} points of defect evidence nearby" if page_risk else ""))})
        for page, points in sorted(risk.items(), key=lambda kv: -kv[1]):
            if page in taken:
                continue
            hits = sum(1 for f in findings if page in (f.get("affected_pages") or [f.get("page_url")]))
            if hits < 2:
                options.append({"action": "verify", "target": page, "score": round(points * 0.5, 4),
                                "factors": {"risk": points, "sightings": hits},
                                "reason": f"only {hits} sighting of a defect here; a second look confirms or clears it"})
        if not options:
            decisions.append({"step": step + 1, "action": "stop", "target": "",
                              "reason": "nothing left that the state says is worth the remaining budget",
                              "cost_minutes": 0.0})
            break
        options.sort(key=lambda o: -o["score"])
        best = options[0]
        cost = VERIFY_MINUTES if best["action"] == "verify" else MINUTES_PER_ACTION
        if cost > budget:
            decisions.append({"step": step + 1, "action": "stop", "target": "",
                              "reason": f"{budget:.1f} minutes left is not enough for another action",
                              "cost_minutes": 0.0})
            break
        decisions.append({"step": step + 1, **best, "cost_minutes": round(cost, 2),
                          "considered": len(options), "verified": False})
        taken.append(best["target"])
        budget -= cost

    return {
        "status": "computed",
        "policy": {"kind": "scoring rule", "trained": False,
                   "inputs": ["reachable unvisited pages", "hops from the entry", "defect evidence per page",
                              "sightings per defect", "remaining budget"],
                   "cost_model": {"explore_minutes": MINUTES_PER_ACTION, "verify_minutes": VERIFY_MINUTES}},
        "decisions": decisions,
        "budget_left_minutes": round(budget, 2),
        "limitations": ["the ranking is a heuristic: it explains itself, but it was not learned from outcomes"],
    }


def replay(steps: Sequence[dict], coverage: dict, findings: Sequence[dict] = ()) -> dict[str, Any]:
    """Compare the policy with what the visitors actually did, using only the state visible at each step."""
    pages = [str(s.get("page_url") or "") for s in steps or [] if s.get("page_url")]
    if not pages:
        return {"status": "no_steps", "agreement": None, "pairs": 0,
                "limitations": ["the run recorded no page visits, so the policy cannot be replayed"]}
    agree = compared = 0
    for i in range(len(pages) - 1):
        seen = pages[: i + 1]
        state = decide(coverage, findings, budget_left_minutes=10.0, visited=seen, max_steps=1)
        chosen = [d for d in state["decisions"] if d["action"] in ("explore", "verify")]
        if not chosen:
            continue
        compared += 1
        target = chosen[0]["target"]
        if target == pages[i + 1] or target.endswith(pages[i + 1]) or pages[i + 1].endswith(target):
            agree += 1
    return {
        "status": "computed",
        "agreement": round(agree / compared, 3) if compared else None,
        "pairs": compared,
        "matched": agree,
        "limitations": ["the replay sees the pages the run visited, not the controls it clicked, so agreement is a "
                        "coarse check of the ranking, not a proof that the policy would have found more"],
    }
