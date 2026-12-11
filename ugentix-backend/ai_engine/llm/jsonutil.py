"""Reading a JSON object out of a model reply that may be fenced, prefixed with chatter, or padded."""
from __future__ import annotations

import json

from .errors import BAD_RESPONSE, ProviderError


def parse_json_object(text: str) -> dict:
    """Extracts the first JSON object from a model reply (tolerates code fences and chatter)."""
    if not text:
        raise ProviderError(provider="", kind=BAD_RESPONSE, message="the model returned an empty reply.")
    s = text.strip()
    if s.startswith("```"):
        s = s.split("```")[1] if len(s.split("```")) > 1 else s
        if s.lstrip().lower().startswith("json"):
            s = s.lstrip()[4:]
    start, depth, in_str, esc = None, 0, False, False
    for i, ch in enumerate(s):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if start is None:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    obj = json.loads(s[start:i + 1])
                except json.JSONDecodeError as e:
                    raise ProviderError(provider="", kind=BAD_RESPONSE,
                                        message=f"the model returned invalid JSON: {e}") from e
                if not isinstance(obj, dict):
                    raise ProviderError(provider="", kind=BAD_RESPONSE,
                                        message="the model returned JSON that is not an object.")
                return obj
    raise ProviderError(provider="", kind=BAD_RESPONSE, message="the model reply did not contain a JSON object.")
