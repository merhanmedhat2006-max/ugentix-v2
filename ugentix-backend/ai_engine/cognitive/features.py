"""Deterministic feature extraction: page and option -> numbers in [0, 1].

Nothing here calls a model. A page dict (the same facts an agent already gets from ``ai_engine.models.Observation``)
is turned into five satisfaction values, where 1.0 always means "good for the user" and 0.0 means "bad":

    speed    the page/action feels fast
    price    the money is visible and legible where the user needs it
    trust    the site gives the signals a cautious visitor looks for
    clarity  the control and the page say what they do
    effort   acting costs the user little (clicks, fields, guesses)

The same pass produces named *signals* (``page_signals``). Signals are raw measurements; ``beliefs`` decides what
each signal means for a persona's beliefs. Keeping measurement and interpretation apart is what makes the whole
layer testable without a browser and without an LLM.
"""
import re
from dataclasses import dataclass

FEATURES: tuple[str, ...] = ("speed", "price", "trust", "clarity", "effort")

FEATURE_LABELS_AR = {"speed": "السرعة", "price": "السعر", "trust": "الثقة", "clarity": "الوضوح", "effort": "المجهود"}

NEUTRAL = 0.55          # what an unknown value is worth: not good, not bad, never a guess
FLOOR = 0.02            # features never reach 0, so a weighted utility is never exactly 0
CEILING = 1.0

# A price is a number next to a currency mark, or one of the words a shop uses instead of the number.
_PRICE_RE = re.compile(
    r"(\d[\d\s,.]{0,9}\s?(?:egp|usd|eur|gbp|sar|aed|\$|£|€))|(?:\$|£|€)\s?\d"
    r"|(?:^|\W)(?:free|pricing|price list|per month|/mo|/month|starting at)(?:\W|$)",
    re.IGNORECASE)
_PRICE_CONTEXT = ("price", "pricing", "plan", "plans", "product", "shop", "store", "subscribe", "subscription",
                  "buy", "cart", "checkout", "package", "packages", "offer", "offers", "cost", "billing")
_TRUST_WORDS = ("privacy", "terms", "refund", "returns", "secure", "guarantee", "guaranteed", "testimonial",
                "review", "reviews", "contact", "about us", "faq", "support", "trusted")
_GENERIC_LABELS = {"click here", "here", "more", "read more", "learn more", "link", "go", "submit", "next",
                   "continue", "details", "open", "view", "see more", "button", "send"}
_SENSITIVE_TYPES = {"password", "email", "tel", "number", "date"}


def clamp01(x: float) -> float:
    """Clamp to [FLOOR, CEILING]; NaN and non-numbers become NEUTRAL (never a silent 0)."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return NEUTRAL
    if v != v:  # NaN
        return NEUTRAL
    return max(FLOOR, min(CEILING, v))


@dataclass(frozen=True)
class FeatureVector:
    """Five satisfaction values in [0, 1] for one option (or one page)."""
    speed: float = NEUTRAL
    price: float = NEUTRAL
    trust: float = NEUTRAL
    clarity: float = NEUTRAL
    effort: float = NEUTRAL

    def get(self, name: str) -> float:
        if name not in FEATURES:
            raise KeyError(f"unknown feature {name!r}; expected one of {FEATURES}")
        return getattr(self, name)

    def values(self) -> dict:
        return {name: getattr(self, name) for name in FEATURES}

    def to_dict(self) -> dict:
        return self.values()

    @classmethod
    def from_dict(cls, data: dict) -> "FeatureVector":
        return cls(**{name: clamp01(data.get(name, NEUTRAL)) for name in FEATURES})

    @classmethod
    def neutral(cls) -> "FeatureVector":
        return cls()


@dataclass(frozen=True)
class PageFeatures:
    """What a page is worth on each feature before any option is chosen, plus the signals behind it."""
    url: str
    features: FeatureVector
    signals: dict            # signal name -> strength in [0, 1]
    load_ms: float | None = None
    price_relevant: bool = False
    price_visible: bool = False


def _text_of(page: dict) -> str:
    parts = [str(page.get("title") or ""), str(page.get("text") or "")]
    for key in ("links", "buttons"):
        for el in page.get(key) or []:
            if isinstance(el, dict):
                parts.append(str(el.get("text") or el.get("name") or ""))
    return " ".join(parts)


def _count_signals(text: str, words: tuple[str, ...]) -> int:
    low = text.lower()
    return sum(1 for w in words if w in low)


def _speed_value(load_ms: float | None) -> float:
    if load_ms is None:
        return NEUTRAL
    if load_ms <= 600:
        return 1.0
    if load_ms >= 4000:
        return FLOOR
    return 1.0 - (load_ms - 600) / (4000 - 600)


def _price_values(page: dict, text: str) -> tuple[float, bool, bool]:
    """(feature value, page looks price-relevant, a price is actually visible)."""
    visible = bool(_PRICE_RE.search(text))
    url = str(page.get("url") or "").lower()
    relevant = any(w in (url + " " + text).lower() for w in _PRICE_CONTEXT)
    if visible:
        return 0.95, relevant, True
    if relevant:
        return 0.12, True, False     # a product/pricing page that hides the number: the interesting case
    return 0.60, False, False        # not a money page at all: price is not what this page is about


def _trust_value(page: dict, text: str) -> float:
    hits = _count_signals(text, _TRUST_WORDS)
    base = 0.35 if str(page.get("url") or "").lower().startswith("https://") else 0.05
    return clamp01(base + min(hits, 4) * 0.16)


def _clarity_value(page: dict, text: str) -> float:
    unnamed = len(page.get("unnamed_controls") or [])
    unlabeled = len(page.get("unlabeled_inputs") or [])
    links = len(page.get("links") or [])
    value = 0.90
    value -= min(unnamed, 3) * 0.12
    value -= min(unlabeled, 3) * 0.10
    if not str(page.get("title") or "").strip():
        value -= 0.25
    if not page.get("headings") and len(text) > 200:
        value -= 0.15
    if links > 40:
        value -= 0.10               # too many doors is its own kind of unclear
    return clamp01(value)


def _effort_value(page: dict) -> float:
    inputs = len(page.get("inputs") or [])
    forms = len(page.get("forms") or [])
    value = 0.90 - min(inputs, 5) * 0.08 - (0.06 if forms > 1 else 0.0)
    return clamp01(value)


def page_signals(page: dict) -> dict:
    """Raw measurements, each in [0, 1], that ``beliefs`` interprets. No thresholds, no judgement."""
    text = _text_of(page)
    _, relevant, visible = _price_values(page, text)
    unnamed = len(page.get("unnamed_controls") or [])
    unlabeled = len(page.get("unlabeled_inputs") or [])
    load_ms = page.get("load_ms")
    if not isinstance(load_ms, (int, float)) or isinstance(load_ms, bool):
        load_ms = None
    inputs = len(page.get("inputs") or [])
    return {
        "price_visible": 1.0 if visible else 0.0,
        "price_expected_missing": 1.0 if (relevant and not visible) else 0.0,
        "trust_markers": min(1.0, _count_signals(text, _TRUST_WORDS) / 3),
        "secure_transport": 1.0 if str(page.get("url") or "").lower().startswith("https://") else 0.0,
        "slow_load": 0.0 if load_ms is None else clamp01((float(load_ms) - 1200) / 2800),
        "clutter": clamp01((unnamed + unlabeled) / 3 + max(0, len(page.get("links") or []) - 40) / 40),
        "clear_headings": 1.0 if page.get("headings") else 0.0,
        "form_heavy": clamp01(inputs / 4),
        "dead_end": 0.0 if (page.get("links") or page.get("buttons") or page.get("inputs")) else 1.0,
    }


def page_features(page: dict) -> PageFeatures:
    """Page-level feature values. Deterministic: the same dict always gives the same numbers."""
    text = _text_of(page)
    price, relevant, visible = _price_values(page, text)
    load_ms = page.get("load_ms")
    return PageFeatures(
        url=str(page.get("url") or ""),
        features=FeatureVector(
            speed=_speed_value(load_ms if isinstance(load_ms, (int, float)) else None),
            price=price,
            trust=_trust_value(page, text),
            clarity=_clarity_value(page, text),
            effort=_effort_value(page),
        ),
        signals=page_signals(page),
        load_ms=float(load_ms) if isinstance(load_ms, (int, float)) else None,
        price_relevant=relevant,
        price_visible=visible,
    )


def label_clarity(label: str) -> float:
    """How well a control's own words say what it does."""
    text = (label or "").strip()
    if not text:
        return FLOOR
    low = text.lower()
    if low in _GENERIC_LABELS:
        return 0.25
    words = [w for w in re.split(r"\s+", low) if w]
    if len(words) == 1:
        return 0.55
    if len(words) >= 2:
        return 0.95 if len(text) >= 6 else 0.75
    return 0.35


def option_features(option: dict, page: PageFeatures) -> FeatureVector:
    """Per-option feature values: the page's own values, adjusted by what this specific action costs."""
    action = str(option.get("action") or option.get("kind") or "click").lower()
    label = str(option.get("label") or option.get("text") or "")
    kind = str(option.get("kind") or "link").lower()
    base = page.features

    # speed: a scroll or a back is instant; a fill or a click depends on the page it lands on
    speed = base.speed
    if action in ("scroll", "back", "tab"):
        speed = 1.0
    elif action == "fill":
        speed = clamp01(0.25 + 0.75 * base.speed)

    # price: following something that names money is worth more to a price-sensitive user
    price = base.price
    low = label.lower()
    if any(w in low for w in ("price", "pricing", "plan", "cost", "buy", "offer", "package", "subscribe")):
        price = clamp01(max(base.price, 0.85 if page.price_visible else 0.45))
    elif page.price_visible:
        price = clamp01(base.price)

    # trust: a control that names privacy/terms/contact is the cautious visitor's next step
    trust = base.trust
    if any(w in low for w in ("privacy", "terms", "refund", "guarantee", "contact", "about", "faq", "secure")):
        trust = clamp01(max(base.trust, 0.80))

    # clarity: this control's own label, blended with the page's
    clarity = clamp01(0.45 * label_clarity(label) + 0.55 * base.clarity)

    # effort: fields to fill and form work cost more than a single click
    effort = base.effort
    if action == "fill":
        effort = clamp01(effort - 0.12)
    elif kind == "input" or str(option.get("type") or "") in _SENSITIVE_TYPES:
        effort = clamp01(effort - 0.18)
    elif action in ("scroll", "back", "tab"):
        effort = clamp01(effort + 0.05)

    return FeatureVector(speed=speed, price=price, trust=trust, clarity=clarity, effort=effort)
