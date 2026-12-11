"""The output the research note promises: not "the site has a problem" but "the site has this problem *for whom*".

Same site, same goal, several personas. Every friction the runs recorded is grouped by page and kind and classified:

    universal              every persona in the run reached the page and every one of them hit it
    persona_specific       some of the personas that reached the page hit it, not all
    insufficient_evidence  one persona reached the page, or not every persona did

That third class is the one that keeps the report honest: with one agent on a page, a persona-specific finding and a
universal one look identical, and this module refuses to guess between them. The classification is the unit the
experiment measures (agreement with real-user sessions, per segment).
"""
from dataclasses import dataclass, field

from .features import FEATURES

UNIVERSAL = "universal"
PERSONA_SPECIFIC = "persona_specific"
INSUFFICIENT = "insufficient_evidence"

REASON_ALL = "all_personas_hit"
REASON_SUBSET = "subset_hit"
REASON_SINGLE = "single_persona_reached"
REASON_PARTIAL = "incomplete_coverage"


def page_key(url: str) -> str:
    """A comparison key for a URL: host lowercased, no fragment, no trailing slash. Query kept (it can matter)."""
    text = (url or "").strip()
    if not text:
        return ""
    text = text.split("#", 1)[0]
    if "://" in text:
        scheme, rest = text.split("://", 1)
        scheme = scheme.lower()
    else:
        scheme, rest = "https", text
    host, _, path = rest.partition("/")
    host = host.lower()
    for default in (":80", ":443"):
        if host.endswith(default):
            host = host[: -len(default)]
    path = ("/" + path).rstrip("/")
    return f"{scheme}://{host}{path}"


@dataclass(frozen=True)
class FrictionPoint:
    """One (page, kind) pair, with who reached it, who hit it, and how it is classified."""
    page_url: str
    kind: str
    classification: str
    reason: str
    personas_reached: tuple = ()
    personas_affected: tuple = ()
    features: dict = field(default_factory=dict)      # persona id -> the feature that hurt most
    feature_split: dict = field(default_factory=dict)  # feature -> how many personas blamed it
    dominant_feature: str = ""                         # set only when one feature has a strict majority
    max_severity: float = 0.0

    @property
    def share(self) -> float:
        return len(self.personas_affected) / len(self.personas_reached) if self.personas_reached else 0.0

    @property
    def universal(self) -> bool:
        return self.classification == UNIVERSAL

    def to_dict(self) -> dict:
        return {"page_url": self.page_url, "kind": self.kind, "classification": self.classification,
                "reason": self.reason, "personas_reached": list(self.personas_reached),
                "personas_affected": list(self.personas_affected), "features": dict(self.features),
                "feature_split": dict(self.feature_split), "dominant_feature": self.dominant_feature,
                "max_severity": round(self.max_severity, 6),
                "share": round(self.share, 6)}

    @classmethod
    def from_dict(cls, data: dict) -> "FrictionPoint":
        return cls(page_url=data.get("page_url", ""), kind=data.get("kind", ""),
                   classification=data.get("classification", INSUFFICIENT), reason=data.get("reason", ""),
                   personas_reached=tuple(data.get("personas_reached") or ()),
                   personas_affected=tuple(data.get("personas_affected") or ()),
                   features=dict(data.get("features") or {}),
                   feature_split={k: int(v) for k, v in (data.get("feature_split") or {}).items()},
                   dominant_feature=data.get("dominant_feature", ""),
                   max_severity=float(data.get("max_severity", 0.0)))


@dataclass(frozen=True)
class ComparisonReport:
    """The whole matrix: every run, every friction point, and where each persona gave up."""
    persona_ids: tuple = ()
    points: tuple = ()
    surrender_map: dict = field(default_factory=dict)   # persona id -> {"page_url", "step"}
    runs: tuple = ()                                    # the AgentRun objects (not serialized)

    # --- counts ---
    def count(self, classification: str) -> int:
        return sum(1 for p in self.points if p.classification == classification)

    @property
    def universal(self) -> tuple:
        return tuple(p for p in self.points if p.classification == UNIVERSAL)

    @property
    def persona_specific(self) -> tuple:
        return tuple(p for p in self.points if p.classification == PERSONA_SPECIFIC)

    @property
    def insufficient(self) -> tuple:
        return tuple(p for p in self.points if p.classification == INSUFFICIENT)

    def for_persona(self, persona_id: str) -> tuple:
        return tuple(p for p in self.points if persona_id in p.personas_affected)

    def feature_counts(self) -> dict:
        """How often each feature was the thing that hurt, counted once per persona (not per page)."""
        counts = {f: 0 for f in FEATURES}
        for point in self.points:
            for feature in point.features.values():
                if feature in counts:
                    counts[feature] += 1
        return counts

    def headline_lines(self) -> list:
        """One short line per point, in the shape a report paragraph can be built from."""
        out = []
        for p in self.points:
            who = ", ".join(p.personas_affected) or "nobody"
            cause = p.dominant_feature or ("mixed: " + ", ".join(f"{k}x{v}" for k, v in p.feature_split.items())
                                           if p.feature_split else "")
            out.append(f"{p.page_url or '(unknown)'} | {p.kind}"
                       f"{' (' + cause + ')' if cause else ''}"
                       f" -> {p.classification}: {len(p.personas_affected)}/{len(p.personas_reached)}"
                       f" [{who}]")
        return out

    def to_dict(self) -> dict:
        return {"persona_ids": list(self.persona_ids), "points": [p.to_dict() for p in self.points],
                "surrender_map": {k: dict(v) for k, v in self.surrender_map.items()},
                "counts": {c: self.count(c) for c in (UNIVERSAL, PERSONA_SPECIFIC, INSUFFICIENT)}}

    @classmethod
    def from_dict(cls, data: dict) -> "ComparisonReport":
        return cls(persona_ids=tuple(data.get("persona_ids") or ()),
                   points=tuple(FrictionPoint.from_dict(p) for p in data.get("points") or ()),
                   surrender_map={k: dict(v) for k, v in (data.get("surrender_map") or {}).items()})


def surrender_points(runs) -> dict:
    """Where each persona gave up: {persona_id: {"page_url": ..., "step": ... or None}}."""
    out = {}
    for run in runs:
        event = run.surrender_event
        out[run.persona_id] = {"page_url": event.page_url if event else "", "step": event.step if event else None}
    return out


def compare_runs(runs, persona_ids=None) -> ComparisonReport:
    """Group every friction by (page, kind) and classify it against the whole persona matrix."""
    runs = list(runs)
    ids = tuple(persona_ids) if persona_ids is not None else tuple(r.persona_id for r in runs)
    total = len(ids)

    reached: dict = {}       # (page key, page url) -> set of persona ids that reached the page
    hit: dict = {}           # (page key, kind) -> {persona id: (feature, severity)}
    for run in runs:
        for event in run.events:
            key = page_key(event.page_url)
            reached.setdefault(key, {"url": event.page_url, "personas": set()})["personas"].add(run.persona_id)
            for friction in event.frictions:
                bucket = hit.setdefault((key, friction.kind), {})
                feature, severity = bucket.get(run.persona_id, ("", 0.0))
                if not feature and friction.feature:
                    feature = friction.feature
                bucket[run.persona_id] = (feature, max(severity, friction.severity))

    points = []
    for (key, kind), bucket in hit.items():
        page_url = reached.get(key, {}).get("url", "")
        personas_reached = tuple(sorted(reached.get(key, {}).get("personas", set())))
        personas_affected = tuple(sorted(bucket))
        if len(personas_reached) <= 1:
            classification, reason = INSUFFICIENT, REASON_SINGLE
        elif len(personas_affected) == len(personas_reached):
            if len(personas_reached) == total:
                classification, reason = UNIVERSAL, REASON_ALL
            else:
                classification, reason = INSUFFICIENT, REASON_PARTIAL
        else:
            classification, reason = PERSONA_SPECIFIC, REASON_SUBSET

        feature_votes: dict = {}
        for persona_id, (feature, _sev) in bucket.items():
            if feature:
                feature_votes[feature] = feature_votes.get(feature, 0) + 1
        dominant = ""
        if feature_votes:
            top = max(FEATURES, key=lambda f: (feature_votes.get(f, 0), -FEATURES.index(f)))
            # only a strict majority earns the label: "everyone broke here for different reasons" is a
            # different finding from "everyone broke here because of the price", and the report must not blur them
            if feature_votes[top] * 2 > len(personas_affected):
                dominant = top
        points.append(FrictionPoint(
            page_url=page_url, kind=kind, classification=classification, reason=reason,
            personas_reached=personas_reached, personas_affected=personas_affected,
            features={pid: feat for pid, (feat, _s) in sorted(bucket.items()) if feat},
            feature_split=dict(sorted(feature_votes.items())),
            dominant_feature=dominant,
            max_severity=max((s for _f, s in bucket.values()), default=0.0)))

    points.sort(key=lambda p: (p.page_url, p.kind))
    return ComparisonReport(persona_ids=ids, points=tuple(points), surrender_map=surrender_points(runs),
                            runs=tuple(runs))


def abandonment_agreement(predicted: dict, truth: dict) -> dict:
    """The experiment's headline metric: how often the persona left where the real user left.

    ``predicted`` is ``surrender_points`` output; ``truth`` is {persona id: url where the real user abandoned}.
    Personas missing from either side are counted as ``uncompared`` rather than as hits.
    """
    compared, matched, misses, uncompared = 0, 0, [], []
    for persona_id in sorted(set(truth) | set(predicted)):
        want = truth.get(persona_id)
        got = (predicted.get(persona_id) or {}).get("page_url", "")
        if not want or not got:
            uncompared.append(persona_id)
            continue
        compared += 1
        if page_key(got) == page_key(want):
            matched += 1
        else:
            misses.append({"persona_id": persona_id, "predicted": got, "truth": want})
    return {"compared": compared, "matched": matched, "misses": misses, "uncompared": sorted(uncompared),
            "agreement": (matched / compared) if compared else 0.0}
