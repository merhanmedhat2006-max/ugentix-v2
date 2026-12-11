"""Normalized provider errors: one closed set of kinds the failover logic can act on.

Every provider adapter turns whatever it got - an HTTP status, a provider-specific JSON body, a socket error -
into one :class:`ProviderError`. The manager never parses provider prose: it reads ``kind``, ``retryable`` and
``retry_after_s``. A new provider therefore cannot smuggle new failure semantics into the failover decisions.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

RATE_LIMIT = "rate_limit"
QUOTA_EXHAUSTED = "quota_exhausted"
AUTH = "auth"
INVALID_REQUEST = "invalid_request"
SERVER = "server"
NETWORK = "network"
TIMEOUT = "timeout"
BAD_RESPONSE = "bad_response"
CAPABILITY = "capability"
NO_PROVIDER = "no_provider"
BUDGET = "budget"
POLICY = "policy"

#: Transport-level cause reported inside a network error, so a dead address is not retried.
REFUSED = "refused"

KINDS = (RATE_LIMIT, QUOTA_EXHAUSTED, AUTH, INVALID_REQUEST, SERVER, NETWORK, TIMEOUT, BAD_RESPONSE, CAPABILITY,
         NO_PROVIDER, BUDGET, POLICY)

#: Worth retrying on the same provider (with backoff).
RETRYABLE = frozenset({RATE_LIMIT, SERVER, NETWORK, TIMEOUT})
#: The provider cannot serve this call: the manager records it and moves to the next provider.
SWITCHABLE = frozenset({RATE_LIMIT, QUOTA_EXHAUSTED, AUTH, INVALID_REQUEST, SERVER, NETWORK, TIMEOUT, BAD_RESPONSE})

#: Body markers that mean "this account is out of allowance", not "slow down for a moment".
AUTH_MARKERS = ("api_key_invalid", "api key not valid", "api key expired", "invalid api key",
                "incorrect api key", "unauthorized", "unauthenticated", "permission denied")
QUOTA_MARKERS = ("insufficient_quota", "exceeded your current quota", "exceeded its quota", "quota_exceeded",
                 "billing", "payment required", "no credits", "out of credits", "credit balance", "per day",
                 "daily limit", "daily quota", "monthly limit", "free tier limit", "resource has been exhausted")
#: Markers that mean "temporary rate limit", even when the status is 429.
RATE_MARKERS = ("per minute", "per_minute", "requests per minute", "rate limit", "ratelimit", "too many requests",
                "retrydelay", "retry after", "throttl")


class LLMError(Exception):
    """A model call failed (network, auth, quota, bad JSON...). Callers fall back to the rule-based path."""


class TransportError(Exception):
    """A request produced no HTTP response at all: DNS, refused connection, TLS, timeout."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass
class ProviderError(LLMError):
    """One provider failure, normalized.

    ``kind`` is one of :data:`KINDS`. ``retry_after_s`` carries the provider's own hint when it sent one, so the
    manager waits exactly that long instead of guessing. ``detail`` holds machine-readable extras (missing
    capabilities, schema problems, the provider's error code) and never the API key.
    """

    provider: str
    kind: str
    message: str
    http_status: int | None = None
    retry_after_s: float | None = None
    detail: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            self.kind = BAD_RESPONSE
        Exception.__init__(self, str(self))

    @property
    def retryable(self) -> bool:
        return self.kind in RETRYABLE

    def as_dict(self) -> dict:
        return {"provider": self.provider, "kind": self.kind, "message": self.message,
                "http_status": self.http_status, "retry_after_s": self.retry_after_s, "detail": dict(self.detail)}

    def __str__(self) -> str:  # never includes a key: adapters redact before they build the message
        return f"{self.provider}: {self.kind}: {self.message}" if self.provider else f"{self.kind}: {self.message}"


def parse_retry_after(headers: Mapping[str, str] | None) -> float | None:
    """Seconds from a Retry-After header (delta-seconds form). HTTP-date form is reported as None."""
    if not headers:
        return None
    lowered = {str(k).lower(): v for k, v in headers.items()}
    raw = str(lowered.get("retry-after") or "").strip()
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


def _squash(text: Any, limit: int = 400) -> str:
    return " ".join(str(text or "").split())[:limit]


def _json_body(body: Any) -> dict:
    if isinstance(body, dict):
        return body
    if not body:
        return {}
    try:
        parsed = json.loads(body)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def provider_message(body: Any) -> str:
    """The provider's own human message, from the shapes Gemini and OpenAI-compatible APIs use."""
    payload = _json_body(body)
    err = payload.get("error")
    if isinstance(err, dict):
        return _squash(err.get("message") or err.get("status") or "")
    if isinstance(err, str):
        return _squash(err)
    for key in ("message", "detail", "error_description"):
        if payload.get(key):
            return _squash(payload[key])
    return _squash(body, 300)


def provider_code(body: Any) -> str:
    """The provider's machine code when it sent one (Gemini: ``error.status``; OpenAI: ``error.code``)."""
    payload = _json_body(body)
    err = payload.get("error")
    if isinstance(err, dict):
        return _squash(err.get("status") or err.get("code") or err.get("type") or "", 60)
    return ""


PER_MINUTE_MARKERS = ("per minute", "per_minute", "tokens per minute", "requests per minute",
                      "tokens per day", "tpm", "rpm", "rate limit reached", "rate_limit_reached")


def looks_like_exhausted_quota(text: str) -> bool:
    lowered = (text or "").lower()
    # A per-minute or per-day window clears on its own: that is a rate limit to wait out, not a spent quota.
    # Groq's message says "Rate limit reached ... on tokens per minute (TPM)" and would otherwise park for 15 min.
    if any(marker in lowered for marker in PER_MINUTE_MARKERS):
        return False
    if any(marker in lowered for marker in QUOTA_MARKERS):
        return True
    # Gemini reports RESOURCE_EXHAUSTED for both per-minute and per-day limits; only the second is a quota.
    return "resource_exhausted" in lowered and "per minute" not in lowered and "per_minute" not in lowered


def classify_response(provider: str, status: int, body: Any, headers: Mapping[str, str] | None = None,
                      secrets: Iterable[str] = ()) -> ProviderError:
    """Turn an HTTP status plus its body into a :class:`ProviderError` with the right kind."""
    message = provider_message(body)
    for secret in secrets:
        if secret:
            message = message.replace(secret, "[redacted]")
    text = f"{message} {_squash(body, 800)}".lower()
    code = provider_code(body)
    retry_after = parse_retry_after(headers)
    if status == 401:
        kind = AUTH
    elif status == 402:
        kind = QUOTA_EXHAUSTED
    elif status == 403:
        kind = QUOTA_EXHAUSTED if looks_like_exhausted_quota(text) else AUTH
    elif status == 429:
        kind = QUOTA_EXHAUSTED if looks_like_exhausted_quota(text) else RATE_LIMIT
    elif status in (408, 504):
        kind = TIMEOUT
    elif status >= 500:
        kind = SERVER
    elif status >= 400:
        # Google answers a bad key with HTTP 400 (API_KEY_INVALID), not 401: that is an auth rejection, and it
        # needs the long auth cooldown and the dashboard's "key rejected", not the generic bad-request path.
        kind = AUTH if any(marker in text for marker in AUTH_MARKERS) else INVALID_REQUEST
    else:
        kind = BAD_RESPONSE
    if kind == RATE_LIMIT and retry_after is None and any(m in text for m in RATE_MARKERS):
        retry_after = None  # the hint, when there is one, was already read from the header
    return ProviderError(provider=provider, kind=kind, message=message or f"HTTP {status}", http_status=status,
                         retry_after_s=retry_after, detail={"provider_code": code} if code else {})


def classify_transport(provider: str, error: TransportError) -> ProviderError:
    kind = TIMEOUT if error.kind == TIMEOUT else NETWORK
    return ProviderError(provider=provider, kind=kind, message=error.message, detail={"transport": error.kind})


def is_retryable(error: "ProviderError") -> bool:
    """Retryable and worth retrying *here*: a refused connection or a dead address will not fix itself."""
    if not error.retryable:
        return False
    return str(error.detail.get("transport", "")) != REFUSED
