"""Comparing one run with the run that followed it: what got fixed, what did not, what is new.

The comparison is a set operation over findings, not a judgement. A finding is identified by the defect code the
detector assigned and the page it was found on, which is the same identity the report groups by, so the same defect
seen twice counts once. Nothing here re-tests a page: it reads what two stored runs recorded.

A previous finding is reported as *unverified* rather than *fixed* when the new run never loaded its page. Absence
of evidence is not evidence of a fix, and a page that was not visited cannot have been checked.
"""
from __future__ import annotations

from typing import Any, Iterable, Sequence

from ..graph.model import normalize_url


def _key(issue: dict) -> tuple[str, str]:
    """The identity a finding keeps across runs: its defect code (or type) and the page it was found on."""
    code = str(issue.get("code") or issue.get("issue_type") or "").strip()
    return code, normalize_url(str(issue.get("page_url") or ""))


def _row(issue: dict, status: str, previous_issue_id: str | None = None) -> dict[str, Any]:
    return {
        "status": status,
        "code": str(issue.get("code") or issue.get("issue_type") or ""),
        "issue_type": str(issue.get("issue_type") or ""),
        "severity": str(issue.get("severity") or ""),
        "page_url": str(issue.get("page_url") or ""),
        "description": str(issue.get("description") or "")[:400],
        "issue_id": issue.get("issue_id"),
        "previous_issue_id": previous_issue_id,
    }


def compare(previous: Sequence[dict], current: Sequence[dict], pages_visited: Iterable[str] = (),
            previous_label: str = "", current_label: str = "") -> dict[str, Any]:
    """Bucket the findings of two runs: fixed, unresolved, new and unverified.

    ``pages_visited`` is every page the newer run actually loaded. When it is empty nothing can be called fixed,
    because no page is known to have been re-checked.
    """
    prev = {}
    for issue in previous or ():
        prev.setdefault(_key(issue), issue)
    cur = {}
    for issue in current or ():
        cur.setdefault(_key(issue), issue)

    visited = {normalize_url(str(p)) for p in pages_visited or () if p}

    fixed, unresolved, new, unverified = [], [], [], []
    for key, issue in prev.items():
        if key in cur:
            unresolved.append(_row(cur[key], "unresolved", issue.get("issue_id")))
            continue
        page = key[1]
        if not visited or not page or page not in visited:
            unverified.append(_row(issue, "unverified", issue.get("issue_id")))
        else:
            fixed.append(_row(issue, "fixed", issue.get("issue_id")))
    for key, issue in cur.items():
        if key not in prev:
            new.append(_row(issue, "new"))

    checked = len(visited)
    return {
        "previous_label": previous_label,
        "current_label": current_label,
        "pages_rechecked": checked,
        "summary": {
            "fixed": len(fixed), "unresolved": len(unresolved), "new": len(new), "unverified": len(unverified),
            "previous_total": len(prev), "current_total": len(cur),
        },
        "fixed": fixed,
        "unresolved": unresolved,
        "new": new,
        "unverified": unverified,
        "method": ("Findings are matched by defect code and page. A finding missing from the newer run counts as "
                   "fixed only when that page was loaded again in the newer run; otherwise it is unverified. "
                   "Nothing here re-runs a browser, and no marketing performance is claimed."),
    }
