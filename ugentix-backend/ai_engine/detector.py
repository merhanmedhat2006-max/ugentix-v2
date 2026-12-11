"""Journey Analyzer + Issue Detector (INTERFACES.md 1.3-E).

Turns recorded journeys (steps) and raw page checks into Detected Issues (2.5). Pure functions: easy to unit-test.
Issue types: broken_link, repeated_failure, incomplete_goal, missing_label, keyboard_trap, accessibility,
navigation, functional, usability, performance.
"""
import re
from dataclasses import dataclass, field

from .models import PageCheck, Step

SLOW_MS, VERY_SLOW_MS = 3000, 6000

RECOMMENDATIONS = {
    "broken_link": "Fix or remove links that lead to missing pages, and add a helpful 404 page.",
    "repeated_failure": "Show clear feedback when an action fails and make sure the control responds on the first try.",
    "missing_label": "Give every form field and image a programmatic label or text alternative.",
    "keyboard_trap": "Make sure every interactive element can be reached and left with the keyboard.",
    "incomplete_goal": "Simplify the workflow and make the next step obvious at every stage.",
    "accessibility": "Add a visible label or accessible name to the affected element and follow the WCAG basics.",
    "navigation": "Add a clearer link or a way back from this page.",
    "functional": "Check the failing request or script error and make sure valid input is accepted.",
    "usability": "Make the main action easier to find and give clear feedback after every interaction.",
    "performance": "Reduce page weight (images, scripts), enable caching and compression, and check server response time.",
}


@dataclass
class Finding:
    issue_type: str
    severity: str
    description: str
    page_url: str
    agent_id: str                       # the agent that reported it first
    recommendation: str | None = None   # generated from captured evidence, never a static type template
    evidence: list[dict] = field(default_factory=list)
    # Every agent that hit the same defect. The issue is reported once, but who hit it is what the persona
    # comparison needs: a defect four personas share and one only the price hunter hits are different findings.
    agents: list = field(default_factory=list)
    # A stable identity for the kind of defect, plus the values its sentence needs. The UI renders the sentence
    # from these in either language, so no English prose has to travel to an Arabic screen.
    code: str = ""
    params: dict = field(default_factory=dict)

    @property
    def attributed_to(self) -> list:
        return list(dict.fromkeys(self.agents or [self.agent_id]))


def defect_key(f: "Finding") -> tuple:
    """The identity of a defect: two agents hitting it must land on the same key (and so on the same issue)."""
    if f.issue_type == "broken_link":
        return (f.issue_type, f.page_url)
    return (f.issue_type, f.page_url, f.description)


MIXED_CONTENT = "mixed_content"


def defect_code(f: "Finding") -> str:
    """The kind of defect, independent of which detector worded it.

    The jQuery script blocked on 24 catalogue pages is reported twice - once as a failed request, once as a console
    error - because two detectors see it. Both descriptions name a mixed-content block, so both land on the same
    code and the report can show it as one finding.
    """
    text = f"{f.description} {' '.join(str(v) for v in (f.params or {}).values())}".lower()
    if "mixed content" in text or "mixed-content" in text:
        return MIXED_CONTENT
    return f.code or f.issue_type


def _sev_rank(s: str) -> int:
    return {"low": 0, "medium": 1, "high": 2}[s]


class IssueDetector:
    def __init__(self):
        self._seen: dict[tuple, Finding] = {}      # defect key -> the finding that was reported for it
        self._reported: set[tuple] = set()         # (agent, defect key) -> already reported for that agent

    def analyze(self, agent_id: str, steps: list[Step], checks: list[PageCheck]) -> list[Finding]:
        """The findings this agent is the first to report. Deduplicated across agents, never duplicated per agent."""
        return self.analyze_all(agent_id, steps, checks)[0]

    def analyze_all(self, agent_id: str, steps: list[Step],
                    checks: list[PageCheck]) -> tuple[list[Finding], list[Finding]]:
        """(new findings, every finding this agent touched).

        A defect two agents hit is one issue, reported once: the second agent does not create a second row, it is
        added to the finding's ``agents``. That list is what fixes the old de-duplication, which kept the first
        agent's name and dropped everyone else's.
        """
        found = self._from_journey(agent_id, steps)
        for check in checks:
            for finding in self._from_check(check):
                finding.evidence.extend(check.detail.get("evidence") or [])
                found.append(finding)
        for finding in found:
            matching_steps = [step for step in steps if step.page_url == finding.page_url and step.meta.get("evidence")]
            if matching_steps:
                finding.evidence.extend(matching_steps[-1].meta["evidence"])
        new: list[Finding] = []
        touched: list[Finding] = []
        for f in found:
            key = defect_key(f)
            if (agent_id, key) in self._reported:
                continue
            self._reported.add((agent_id, key))
            existing = self._seen.get(key)
            if existing is not None:
                if f.agent_id not in existing.agents:
                    existing.agents.append(f.agent_id)
                touched.append(existing)
                continue
            f.agents = [f.agent_id]
            self._seen[key] = f
            new.append(f)
            touched.append(f)
        return sorted(new, key=lambda f: -_sev_rank(f.severity)), touched

    # --- journey analysis ---
    @staticmethod
    def _from_journey(agent_id: str, steps: list[Step]) -> list[Finding]:
        res: list[Finding] = []
        i = 0
        while i < len(steps):
            s = steps[i]
            if s.ok or s.meta.get("covered"):
                i += 1
                continue
            # run of consecutive failures of the same action type on the same page = repeated unsuccessful action
            j = i
            while j + 1 < len(steps) and not steps[j + 1].ok and steps[j + 1].action_type == s.action_type and steps[j + 1].page_url == s.page_url:
                j += 1
            run = j - i + 1
            if s.meta.get("kind") == "goal":
                res.append(Finding("incomplete_goal", "high", f"The agent could not complete the goal: {s.meta.get('goal', s.description)}. {s.message or ''}".strip(), s.page_url, agent_id,
                                   code="goal_not_completed", params={"goal": s.meta.get("goal", s.description)}))
            elif s.error_code and s.error_code.startswith("HTTP_4") or s.error_code in ("HTTP_404", "HTTP_410"):
                res.append(Finding("broken_link", "medium" if s.error_code != "HTTP_404" else "high",
                                   f"A link led to a page that could not be reached ({s.error_code.replace('HTTP_', 'HTTP ')}). {s.meta.get('found_on', '')}".strip(), s.page_url, agent_id,
                                   code="link_http_error", params={"status": s.error_code.replace("HTTP_", "")}))
            elif s.error_code and s.error_code.startswith("HTTP_5"):
                res.append(Finding("functional", "high", f"The server returned {s.error_code.replace('HTTP_', 'HTTP ')} for this page.", s.page_url, agent_id,
                                   code="server_error", params={"status": s.error_code.replace("HTTP_", "")}))
            elif s.error_code in ("NAVIGATION_TIMEOUT", "NAVIGATION_FAILED"):
                res.append(Finding("broken_link", "high", f"The page could not be loaded ({s.message or s.error_code}).", s.page_url, agent_id,
                                   code="page_not_loaded", params={"reason": s.message or s.error_code}))
            elif s.error_code == "BLOCKED_TARGET":
                pass  # a safety block, not a defect of the application
            elif run >= 2:
                res.append(Finding("repeated_failure", "medium", f"The same action failed {run} times in a row: {re.sub(r' [(]attempt [0-9]+[)]', '', s.description)}.", s.page_url, agent_id,
                                   code="action_failed_repeatedly", params={"count": run, "action": re.sub(r" \(attempt [0-9]+\)", "", s.description)}))
            elif s.action_type == "click":
                res.append(Finding("usability", "low", f"{s.description} gave no visible reaction.", s.page_url, agent_id,
                                   code="control_no_reaction", params={"action": s.description}))
            else:
                res.append(Finding("functional", "medium", f"{s.description} failed ({s.message or s.error_code}).", s.page_url, agent_id,
                                   code="action_failed", params={"action": s.description, "reason": s.message or s.error_code}))
            i = j + 1
        return res

    # --- page checks ---
    @staticmethod
    def _from_check(c: PageCheck) -> list[Finding]:
        d, a, u = c.detail, c.agent_id, c.page_url
        k = c.kind
        F = lambda t, s, text, code="", params=None: [Finding(t, s, text, u, a, code=code, params=params or {})]  # noqa: E731
        if k == "slow_page":
            ms = d["load_ms"]
            return F("performance", "high" if ms >= VERY_SLOW_MS else "medium", f"The page took {ms / 1000:.1f} s to load; users may give up waiting.", "slow_page", {"seconds": round(ms / 1000, 1)})
        if k == "console_errors":
            return F("functional", "low", f"The page logged {d['count']} JavaScript console error(s), for example: {d['sample']}", "console_errors", {"count": d["count"], "sample": d["sample"]})
        if k == "page_errors":
            return F("functional", "medium", f"The page threw {d['count']} uncaught script error(s), for example: {d['sample']}", "script_errors", {"count": d["count"], "sample": d["sample"]})
        if k == "failed_requests":
            return F("functional", "medium", f"{d['count']} resource request(s) failed on this page, for example {d['sample']}.", "failed_requests", {"count": d["count"], "sample": d["sample"]})
        if k == "dead_end":
            return F("navigation", "medium", "This page has no links, so a user has no way to continue from here.", "dead_end")
        if k == "empty_form_accepted":
            return F("functional", "medium", "A form accepted a submission with every required field empty.", "empty_form_accepted")
        if k == "poor_404":
            return F("navigation", "low", d["text"], "poor_404")
        if k == "unresponsive_control":
            return F("repeated_failure", "medium", f"The control {d['name']!r} did not react after {d['attempts']} clicks.", "control_unresponsive", {"name": d["name"], "attempts": d["attempts"]})
        if k == "form_no_validation":
            return F("usability", "low", "A form has no required fields, so empty or incomplete submissions would not be stopped.", "form_no_validation")
        if k == "missing_title":
            return F("accessibility", "medium", "The page has no title, so screen readers and browser tabs cannot describe it.", "missing_title")
        if k == "missing_lang":
            return F("accessibility", "medium", "The page does not declare its language (html lang attribute).", "missing_lang")
        if k == "no_h1":
            return F("accessibility", "low", "The page has no main heading (h1).", "no_h1")
        if k == "heading_skip":
            return F("accessibility", "low", "Heading levels are skipped (for example h1 followed by h3).", "heading_skip")
        if k == "zoom_blocked":
            return F("accessibility", "medium", "The viewport settings block pinch zoom, which hurts low-vision users.", "zoom_blocked")
        if k == "images_missing_alt":
            return F("missing_label", "high" if d["count"] > 3 else "medium", f"{d['count']} image(s) have no text alternative, for example {d['sample']}.", "images_missing_alt", {"count": d["count"], "sample": d["sample"]})
        if k == "unlabeled_inputs":
            return F("missing_label", "high", f"{d['count']} form field(s) have no accessible label, for example {d['sample']}.", "inputs_unlabeled", {"count": d["count"], "sample": d["sample"]})
        if k == "unnamed_controls":
            return F("missing_label", "high", f"{d['count']} link(s) or button(s) have no accessible name, for example {d['sample']}.", "controls_unnamed", {"count": d["count"], "sample": d["sample"]})
        if k == "keyboard_trap":
            return F("keyboard_trap", "high", f"Keyboard focus got stuck on {d['element']} and could not move on with the Tab key.", "keyboard_trap", {"element": d["element"]})
        if k == "no_focus_indicator":
            return F("accessibility", "medium", f"{d['count']} focusable element(s) show no visible focus indicator.", "focus_indicator_missing", {"count": d["count"]})
        if k == "no_keyboard_focus":
            return F("accessibility", "high", "Pressing Tab never moved focus to any element, so the page cannot be used with a keyboard.", "keyboard_focus_missing")
        if k == "llm_finding":
            # A finding written by the LLM page review; the analysis layer validates type and severity.
            t = d.get("issue_type") if d.get("issue_type") in RECOMMENDATIONS else "usability"
            sev = d.get("severity") if d.get("severity") in ("low", "medium", "high") else "medium"
            return F(t, sev, d.get("text") or "The reviewing agent reported a problem on this page.", "review_note", {"text": d.get("text") or ""})
        return []
