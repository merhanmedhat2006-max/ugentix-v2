"""Plain data structures used inside the engine."""
from dataclasses import dataclass, field


@dataclass
class NavResult:
    ok: bool
    url: str
    status: int | None = None
    load_ms: float | None = None
    ttfb_ms: float | None = None
    error_code: str | None = None
    message: str | None = None


@dataclass
class ClickResult:
    ok: bool
    changed: bool = False          # URL or visible page content changed after the click
    navigated: bool = False
    url: str = ""
    error_code: str | None = None
    message: str | None = None


@dataclass
class Observation:
    """What an agent sees on the current page (Browser Automation -> Agent, INTERFACES.md 1.3-C)."""
    url: str
    title: str = ""
    lang: str = ""
    links: list[dict] = field(default_factory=list)      # {i, text, name, href}
    buttons: list[dict] = field(default_factory=list)    # {i, text, name, disabled, type}
    inputs: list[dict] = field(default_factory=list)     # {i, type, name, label, required, form}
    forms: list[dict] = field(default_factory=list)      # {index, field_count, required_count, submit_i}
    headings: list[int] = field(default_factory=list)
    images_total: int = 0
    images_missing_alt: list[str] = field(default_factory=list)
    unnamed_controls: list[str] = field(default_factory=list)
    unlabeled_inputs: list[str] = field(default_factory=list)
    zoom_blocked: bool = False
    text: str = ""


@dataclass
class PageCheck:
    """A raw detection made by an agent while it works (consumed by the Issue Detector)."""
    agent_id: str
    kind: str
    page_url: str
    detail: dict = field(default_factory=dict)


@dataclass
class Step:
    """One recorded interaction (Agent Action 2.3 + Journey Step 2.4)."""
    agent_id: str
    action_type: str
    description: str
    page_url: str
    ok: bool
    error_code: str | None = None
    message: str | None = None
    meta: dict = field(default_factory=dict)
