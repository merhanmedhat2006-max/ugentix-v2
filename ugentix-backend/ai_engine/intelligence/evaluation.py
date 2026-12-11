"""A reproducible comparison of three ways to turn a run into advice.

The three configurations share the same detector output, because detection happens in the browser and this harness
does not re-run it. What changes is everything after detection: the order pages are judged in, how defects are
weighted, and how the fix plan is chosen. That is stated plainly in ``limitations`` rather than dressed up as a
detection benchmark.

Everything here is computed from the run that is passed in, so the same run always gives the same numbers. The
fingerprint makes that checkable.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Sequence

from . import adaptive, graph_reasoning, optimization

#: The defects planted in tests/sample_site.py, by path. Only used when the run targets that site.
SAMPLE_SITE_TRUTH = {
    "/": ["missing_lang", "heading_skip", "images_missing_alt", "inputs_unlabeled", "poor_404"],
    "/products": ["script_errors"],
    "/contact": ["empty_form_accepted"],
    "/icon": ["controls_unnamed"],
}

SEVERITY = {"high": 3, "medium": 2, "low": 1}


def ground_truth_for(url: str) -> dict[str, Any]:
    """The known defects of the local sample site, or an explicit 'not available' for any other site."""
    host = str(url or "")
    if "127.0.0.1" in host or "localhost" in host:
        total = sum(len(v) for v in SAMPLE_SITE_TRUTH.values())
        return {"available": True, "source": "tests/sample_site.py (defects planted on purpose)",
                "by_path": SAMPLE_SITE_TRUTH, "total": total}
    return {"available": False, "source": "",
            "reason": "no ground truth exists for a live third-party site: nobody declared which defects it has",
            "by_path": {}, "total": 0}


def _path_of(url: str) -> str:
    text = str(url or "")
    for marker in ("://",):
        if marker in text:
            text = text.split(marker, 1)[1]
    slash = text.find("/")
    path = text[slash:] if slash >= 0 else "/"
    return path.split("?")[0].rstrip("/") or "/"


def _covered(findings: Sequence[dict], truth: dict) -> tuple[int, list[str], list[str]]:
    if not truth.get("available"):
        return 0, [], []
    codes = {str(f.get("code")) for f in findings}
    wanted = {(path, code) for path, items in truth["by_path"].items() for code in items}
    found = []
    for f in findings:
        code = str(f.get("code"))
        pages = f.get("affected_pages") or [f.get("page_url") or ""]
        for page in pages:
            if (_path_of(page), code) in wanted:
                found.append(f"{_path_of(page)} {code}")
    matched = sorted(set(found))
    missing = sorted(f"{p} {c}" for p, c in wanted - {(x.split(" ")[0], x.split(" ")[1]) for x in matched})
    return len(matched), matched, missing


def _first_hit_index(pages: Sequence[str], truth: dict) -> int | None:
    if not truth.get("available"):
        return None
    for i, page in enumerate(pages, 1):
        if _path_of(page) in truth["by_path"]:
            return i
    return None


def _fingerprint(pages: Sequence[str], findings: Sequence[dict]) -> str:
    payload = "|".join(sorted(str(p) for p in pages)) + "#" + "|".join(sorted(str(f.get("code")) for f in findings))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def run(pages: Sequence[str], findings: Sequence[dict], steps: Sequence[dict] = (), target_url: str = "",
        segments: Sequence[dict] = (), budget_hours: float = 8.0) -> dict[str, Any]:
    """Run the three configurations over one recorded run and report what each produced."""
    findings = [f for f in findings or [] if f]
    pages = [str(p) for p in pages or []]
    truth = ground_truth_for(target_url)

    graph = graph_reasoning.analyse(steps=steps, findings=findings, name="evaluation")
    priorities = [row["label"] for row in graph.get("priorities") or []]
    ranked_pages = priorities + [p for p in pages if p not in priorities]

    configs: list[dict] = []

    # 1. Detector output only: everything the run found, ordered by severity, no graph, no market.
    baseline_plan = sorted(findings, key=lambda f: (-SEVERITY.get(str(f.get("severity")), 0),
                                                    -len(f.get("affected_pages") or [])))
    covered, matched, missing = _covered(findings, truth)
    configs.append({
        "name": "detector_only",
        "description": "the run's findings ordered by severity, no graph reasoning and no market evidence",
        "metrics": {"defects_found": len(findings), "codes": len({f.get("code") for f in findings}),
                    "pages_inspected": len(pages), "steps": len(steps or []),
                    "ground_truth_covered": covered, "ground_truth_total": truth["total"],
                    "recall": round(covered / truth["total"], 3) if truth["total"] else None,
                    "first_hit_page_index": _first_hit_index(ranked_pages, truth)},
        "plan": {"order": [f.get("code") for f in baseline_plan[:5]],
                 "hours": round(sum(optimization.BASE_HOURS.get(str(f.get("severity")), 4.0) for f in baseline_plan), 1),
                 "precision_at_5": _precision([f.get("code") for f in baseline_plan[:5]], findings, truth)},
    })

    # 2. Graph-guided: the same findings, prioritised and planned with the behaviour graph.
    graph_plan = optimization.build(findings, budget_hours=budget_hours)
    covered_g, matched_g, _ = _covered(findings, truth)
    configs.append({
        "name": "graph_guided",
        "description": "the same findings, ranked and planned with the behaviour graph and an exact budgeted solver",
        "metrics": {"defects_found": len(findings), "codes": len({f.get("code") for f in findings}),
                    "pages_inspected": len(pages), "steps": len(steps or []),
                    "ground_truth_covered": covered_g, "ground_truth_total": truth["total"],
                    "recall": round(covered_g / truth["total"], 3) if truth["total"] else None,
                    "first_hit_page_index": _first_hit_index(ranked_pages, truth),
                    "pages_ranked_by_graph": len(priorities)},
        "plan": {"order": [row["code"] for row in graph_plan.get("selected") or []][:5],
                 "hours": (graph_plan.get("totals") or {}).get("hours"),
                 "precision_at_5": _precision([row["code"] for row in (graph_plan.get("selected") or [])[:5]],
                                              findings, truth),
                 "value": (graph_plan.get("totals") or {}).get("value")},
    })

    # 3. Full: graph plus market segments weighing the plan.
    market_plan = optimization.build(findings, segments=segments, budget_hours=budget_hours)
    configs.append({
        "name": "full_market",
        "description": "graph-guided plan where market segments add weight to the fixes their vocabulary touches",
        "metrics": {"defects_found": len(findings), "codes": len({f.get("code") for f in findings}),
                    "pages_inspected": len(pages), "steps": len(steps or []),
                    "ground_truth_covered": covered_g, "ground_truth_total": truth["total"],
                    "recall": round(covered_g / truth["total"], 3) if truth["total"] else None,
                    "first_hit_page_index": _first_hit_index(ranked_pages, truth),
                    "segments_used": len(segments or [])},
        "plan": {"order": [row["code"] for row in market_plan.get("selected") or []][:5],
                 "hours": (market_plan.get("totals") or {}).get("hours"),
                 "precision_at_5": _precision([row["code"] for row in (market_plan.get("selected") or [])[:5]],
                                              findings, truth),
                 "value": (market_plan.get("totals") or {}).get("value"),
                 "market_effect": market_plan.get("market_effect")},
    })

    ablation = []
    for before, after in zip(configs, configs[1:]):
        ablation.append({
            "from": before["name"], "to": after["name"],
            "delta_precision_at_5": _delta(before["plan"]["precision_at_5"], after["plan"]["precision_at_5"]),
            "delta_value": _delta(before["plan"].get("value"), after["plan"].get("value")),
            "delta_hours": _delta(before["plan"].get("hours"), after["plan"].get("hours")),
        })

    policy = adaptive.decide(graph.get("coverage") or {}, findings, budget_left_minutes=10.0, max_steps=4)
    return {
        "status": "computed",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fingerprint": _fingerprint(pages, findings),
        "target_url": target_url,
        "inputs": {"pages": len(pages), "findings": len(findings), "steps": len(steps or []),
                   "segments": len(segments or []), "budget_hours": budget_hours},
        "ground_truth": {"available": truth["available"], "source": truth.get("source", ""),
                         "reason": truth.get("reason", ""), "total": truth["total"],
                         "matched": matched if truth["available"] else [],
                         "missing": missing if truth["available"] else []},
        "configurations": configs,
        "ablation": ablation,
        "market_effect": market_plan.get("market_effect"),
        "next_actions": policy["decisions"],
        "reproducible": ("deterministic: the same run (fingerprint " + _fingerprint(pages, findings) +
                         ") always produces these numbers"),
        "limitations": [
            "detection is shared by all three configurations (it happens in the browser), so this compares "
            "prioritisation, planning and market weighting, not detector accuracy",
            ("ground truth is available only for the local sample site" if truth["available"]
             else "no ground truth for this target, so recall is reported as not available rather than guessed"),
            "no LLM was used in these numbers; with a model configured the analysis text would differ, the "
            "rankings would not",
        ],
    }


def _precision(codes: Sequence[Any], findings: Sequence[dict], truth: dict) -> float | None:
    """Share of the first five recommendations that close a defect we know is real."""
    if not truth.get("available"):
        return None
    if not codes:
        return 0.0
    real = {code for items in truth["by_path"].values() for code in items}
    hits = sum(1 for code in codes if str(code) in real)
    return round(hits / len(codes), 3)


def _delta(before: Any, after: Any) -> float | None:
    if before is None or after is None:
        return None
    return round(float(after) - float(before), 3)
