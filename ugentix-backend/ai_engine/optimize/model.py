"""Data model for constrained improvement selection.

A `Problem` is what a product team actually faces: a list of candidate
improvements, each with an effort estimate, optional money cost, expected
impact, the defects it fixes and the segments it helps; a budget in engineering
hours; the defects that must be fixed whatever happens; and the weights that
say what "best" means this week.

Nothing here is model-generated. The numbers are inputs; this package only
decides which subset to do first and shows its work.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

SEVERITIES = ("low", "medium", "high", "critical")


class SelectionError(ValueError):
    """The problem itself is malformed (bad id, dependency cycle, unknown ref)."""


@dataclass(frozen=True)
class Improvement:
    """One candidate piece of work."""

    id: str
    title: str = ""
    effort_hours: float = 0.0
    cost: float = 0.0
    impact: float = 0.0                      # 0..1 expected gain in overall quality
    segment_impact: dict[str, float] = field(default_factory=dict)
    defects: tuple[str, ...] = ()            # defect ids this change closes
    dependencies: tuple[str, ...] = ()       # improvement ids that must be done too
    conflicts: tuple[str, ...] = ()          # improvement ids that cannot be done together
    risk: float = 0.0                        # 0..1 chance of introducing regressions
    category: str = ""

    def __post_init__(self) -> None:
        if not str(self.id).strip():
            raise SelectionError("improvement id must not be empty")
        object.__setattr__(self, "segment_impact", dict(self.segment_impact or {}))
        object.__setattr__(self, "defects", tuple(self.defects or ()))
        object.__setattr__(self, "dependencies", tuple(self.dependencies or ()))
        object.__setattr__(self, "conflicts", tuple(self.conflicts or ()))
        for name in ("effort_hours", "cost", "impact", "risk"):
            value = getattr(self, name)
            if float(value) < 0:
                raise SelectionError(f"{self.id}: {name} cannot be negative")
        for segment, value in self.segment_impact.items():
            if float(value) < 0:
                raise SelectionError(f"{self.id}: segment impact for {segment!r} cannot be negative")

    @property
    def label(self) -> str:
        return self.title or self.id

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "effort_hours": self.effort_hours,
            "cost": self.cost,
            "impact": self.impact,
            "segment_impact": dict(self.segment_impact),
            "defects": list(self.defects),
            "dependencies": list(self.dependencies),
            "conflicts": list(self.conflicts),
            "risk": self.risk,
            "category": self.category,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Improvement":
        return cls(
            id=str(data["id"]),
            title=str(data.get("title") or ""),
            effort_hours=float(data.get("effort_hours") or 0),
            cost=float(data.get("cost") or 0),
            impact=float(data.get("impact") or 0),
            segment_impact=dict(data.get("segment_impact") or {}),
            defects=tuple(data.get("defects") or ()),
            dependencies=tuple(data.get("dependencies") or ()),
            conflicts=tuple(data.get("conflicts") or ()),
            risk=float(data.get("risk") or 0),
            category=str(data.get("category") or ""),
        )


@dataclass(frozen=True)
class Defect:
    """A defect the selection may have to cover."""

    id: str
    severity: str = "medium"
    page: str = ""
    segment: str = ""

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise SelectionError(f"defect {self.id}: severity must be one of {SEVERITIES}")

    @property
    def critical(self) -> bool:
        return self.severity == "critical"


@dataclass
class Weights:
    """How much each objective counts. All four are normalised to sum to 1."""

    impact: float = 1.0
    segment: float = 0.5
    effort: float = 0.2
    risk: float = 0.3

    def normalised(self) -> dict[str, float]:
        total = self.impact + self.segment + self.effort + self.risk
        if total <= 0:
            raise SelectionError("at least one weight must be positive")
        return {
            "impact": self.impact / total,
            "segment": self.segment / total,
            "effort": self.effort / total,
            "risk": self.risk / total,
        }

    def replace(self, **changes: float) -> "Weights":
        values = {"impact": self.impact, "segment": self.segment,
                  "effort": self.effort, "risk": self.risk}
        values.update({k: float(v) for k, v in changes.items() if k in values})
        return Weights(**values)

    def to_dict(self) -> dict[str, float]:
        return {"impact": self.impact, "segment": self.segment,
                "effort": self.effort, "risk": self.risk}


@dataclass
class Problem:
    """A selection problem: candidates, budgets, must-fix defects, weights."""

    improvements: list[Improvement]
    budget_hours: float
    budget_cost: float | None = None
    mandatory_defects: tuple[str, ...] = ()
    segment_targets: dict[str, float] = field(default_factory=dict)
    weights: Weights = field(default_factory=Weights)
    name: str = "plan"

    def __post_init__(self) -> None:
        if self.budget_hours < 0:
            raise SelectionError("budget_hours cannot be negative")
        self.improvements = list(self.improvements)
        self.mandatory_defects = tuple(self.mandatory_defects or ())
        self.segment_targets = dict(self.segment_targets or {})
        self._validate()

    # ------------------------------------------------------------ lookups
    @property
    def by_id(self) -> dict[str, Improvement]:
        return {imp.id: imp for imp in self.improvements}

    def covers(self, improvement_id: str) -> tuple[str, ...]:
        return self.by_id[improvement_id].defects

    def coverers(self, defect_id: str) -> list[str]:
        return sorted(imp.id for imp in self.improvements if defect_id in imp.defects)

    def segments(self) -> list[str]:
        found: set[str] = set(self.segment_targets)
        for imp in self.improvements:
            found.update(imp.segment_impact)
        return sorted(found)

    # ------------------------------------------------------------ value
    def value(self, improvement: Improvement, weights: Weights | None = None) -> float:
        """Linear value of selecting one improvement.

        value = w_impact * impact
              + w_segment * mean(segment impacts)
              - w_effort * (effort / budget)
              - w_risk * risk * impact
        """
        w = (weights or self.weights).normalised()
        segment = 0.0
        if improvement.segment_impact:
            segment = sum(improvement.segment_impact.values()) / len(improvement.segment_impact)
        effort_share = (improvement.effort_hours / self.budget_hours) if self.budget_hours else 0.0
        return (w["impact"] * improvement.impact
                + w["segment"] * segment
                - w["effort"] * effort_share
                - w["risk"] * improvement.risk * improvement.impact)

    def values(self, weights: Weights | None = None) -> dict[str, float]:
        return {imp.id: self.value(imp, weights) for imp in self.improvements}

    # ------------------------------------------------------------ checks
    def _validate(self) -> None:
        ids = [imp.id for imp in self.improvements]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            raise SelectionError(f"duplicate improvement ids: {dupes}")
        known = set(ids)
        for imp in self.improvements:
            for dep in imp.dependencies:
                if dep not in known:
                    raise SelectionError(f"{imp.id} depends on unknown improvement {dep!r}")
                if dep == imp.id:
                    raise SelectionError(f"{imp.id} depends on itself")
            for other in imp.conflicts:
                if other not in known:
                    raise SelectionError(f"{imp.id} conflicts with unknown improvement {other!r}")
        self._check_acyclic()
        for defect in self.mandatory_defects:
            if not self.coverers(defect):
                raise SelectionError(
                    f"mandatory defect {defect!r} is covered by no candidate improvement: "
                    "add a fix or drop it from mandatory_defects")

    def _check_acyclic(self) -> None:
        state: dict[str, int] = {}

        def visit(node: str, trail: list[str]) -> None:
            mark = state.get(node, 0)
            if mark == 1:
                cycle = " -> ".join(trail[trail.index(node):] + [node])
                raise SelectionError(f"dependency cycle: {cycle}")
            if mark == 2:
                return
            state[node] = 1
            for dep in self.by_id[node].dependencies:
                visit(dep, trail + [node])
            state[node] = 2

        for imp in self.improvements:
            visit(imp.id, [])

    # ------------------------------------------------------------ closure
    def closure(self, ids: Iterable[str]) -> set[str]:
        """The ids plus every dependency they need, transitively."""
        out: set[str] = set()
        stack = list(ids)
        while stack:
            current = stack.pop()
            if current in out:
                continue
            out.add(current)
            stack.extend(self.by_id[current].dependencies)
        return out

    def conflicts_in(self, ids: Iterable[str]) -> list[tuple[str, str]]:
        chosen = set(ids)
        pairs = []
        for imp in self.improvements:
            for other in imp.conflicts:
                if imp.id in chosen and other in chosen and imp.id < other:
                    pairs.append((imp.id, other))
        return sorted(pairs)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "budget_hours": self.budget_hours,
            "budget_cost": self.budget_cost,
            "mandatory_defects": list(self.mandatory_defects),
            "segment_targets": dict(self.segment_targets),
            "weights": self.weights.to_dict(),
            "improvements": [imp.to_dict() for imp in self.improvements],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Problem":
        weights = data.get("weights") or {}
        return cls(
            improvements=[Improvement.from_dict(d) for d in data.get("improvements") or []],
            budget_hours=float(data.get("budget_hours") or 0),
            budget_cost=(float(data["budget_cost"]) if data.get("budget_cost") is not None else None),
            mandatory_defects=tuple(data.get("mandatory_defects") or ()),
            segment_targets=dict(data.get("segment_targets") or {}),
            weights=Weights(**{k: float(weights.get(k, getattr(Weights(), k)))
                               for k in ("impact", "segment", "effort", "risk")}),
            name=str(data.get("name") or "plan"),
        )
