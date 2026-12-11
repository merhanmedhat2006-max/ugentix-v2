"""What a provider can do, and the checks the manager runs before it relies on it.

Two jobs:

* capability detection - every adapter declares which of the seven features it actually supports, so the manager
  can refuse a vision or tool-calling request on a provider that cannot serve it instead of sending it and
  failing halfway through a run;
* response-schema validation - a structured reply is checked against the schema the caller asked for before the
  run resumes on it. A provider that answers with the wrong shape is a failed call, not a corrupt checkpoint.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Iterable

from .errors import BAD_RESPONSE, CAPABILITY, ProviderError

FEATURES = ("text", "structured_json", "vision", "tool_calling", "streaming", "search_grounding", "web_search")


@dataclass(frozen=True)
class Capabilities:
    """What one provider supports. Conservative by default: nothing is claimed that was not implemented."""

    text: bool = True
    structured_json: bool = False
    vision: bool = False
    tool_calling: bool = False
    streaming: bool = False
    search_grounding: bool = False
    web_search: bool = False

    def supports(self, feature: str) -> bool:
        if feature not in FEATURES:
            raise ValueError(f"unknown capability {feature!r}; known: {', '.join(FEATURES)}")
        return bool(getattr(self, feature))

    def missing(self, required: Iterable[str]) -> list[str]:
        return [f for f in required if not self.supports(f)]

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "Capabilities":
        data = data or {}
        return cls(**{f: bool(data.get(f, False)) for f in FEATURES if f in data} or {})


def require_capabilities(provider: str, capabilities: Capabilities, required: Iterable[str]) -> None:
    """Raise before the request is sent when the provider cannot serve it."""
    missing = capabilities.missing(required)
    if missing:
        raise ProviderError(provider=provider, kind=CAPABILITY,
                            message=f"does not support {', '.join(missing)}",
                            detail={"missing": missing, "supported": capabilities.as_dict()})


_SCHEMA_TYPES = {"object": dict, "array": list, "string": str, "number": (int, float), "integer": int,
                 "boolean": bool, "null": type(None)}


def validate_json_schema(value: Any, schema: dict | None, path: str = "$") -> list[str]:
    """Problems found in ``value`` against a small JSON-Schema subset: type, required, properties, items, enum.

    Deliberately small: the schemas the engine sends are hand-written and simple, and a validator that silently
    accepts everything would defeat the point.
    """
    if not schema:
        return []
    problems: list[str] = []
    expected = schema.get("type")
    if expected:
        wanted = _SCHEMA_TYPES.get(expected)
        if wanted is None:
            return [f"{path}: unsupported schema type {expected!r}"]
        if expected in ("number", "integer") and isinstance(value, bool):
            problems.append(f"{path}: expected {expected}, got boolean")
            return problems
        if not isinstance(value, wanted):
            problems.append(f"{path}: expected {expected}, got {type(value).__name__}")
            return problems
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{path}: {value!r} is not one of {schema['enum']!r}")
    if isinstance(value, dict):
        for name in schema.get("required") or []:
            if name not in value:
                problems.append(f"{path}.{name}: required field is missing")
        for name, sub in (schema.get("properties") or {}).items():
            if name in value:
                problems.extend(validate_json_schema(value[name], sub, f"{path}.{name}"))
    if isinstance(value, list) and schema.get("items"):
        for index, item in enumerate(value):
            problems.extend(validate_json_schema(item, schema["items"], f"{path}[{index}]"))
    return problems


def check_schema(provider: str, payload: Any, schema: dict | None) -> None:
    """Raise a normalized bad-response error when a structured reply does not match its schema."""
    problems = validate_json_schema(payload, schema)
    if problems:
        raise ProviderError(provider=provider, kind=BAD_RESPONSE,
                            message="the structured reply did not match the expected schema",
                            detail={"problems": problems[:8], "problem_count": len(problems)})
