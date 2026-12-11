"""The one place that speaks HTTP to a model provider.

A provider adapter builds a payload and parses a reply; everything about sockets, timeouts, headers and status
codes lives here. The transport returns the raw response for any HTTP status - classification happens in
:mod:`ai_engine.llm.errors` - and raises :class:`TransportError` only when no response was produced at all.

``HttpTransport`` is an interface so the tests can drive provider adapters over scripted responses without a
network, and so a future async client can replace urllib without touching a single adapter.
"""
from __future__ import annotations

import abc
import json
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Iterator

from .errors import NETWORK, REFUSED, TIMEOUT, TransportError

USER_AGENT = "UGENTIX-Engine/1.0"


@dataclass
class HttpResponse:
    status: int
    body: str = ""
    headers: dict = field(default_factory=dict)

    def json(self) -> dict:
        try:
            parsed = json.loads(self.body or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, dict) else {}


class HttpTransport(abc.ABC):
    """POST JSON and return the raw response; optionally stream the body line by line."""

    @abc.abstractmethod
    def post(self, url: str, payload: dict, headers: dict, timeout: float) -> HttpResponse: ...

    def stream(self, url: str, payload: dict, headers: dict, timeout: float) -> Iterator[str]:  # pragma: no cover
        raise NotImplementedError("this transport cannot stream")

    def close(self) -> None:
        return None


class UrllibTransport(HttpTransport):
    """Standard-library HTTP. No third-party dependency, works in the packaged Windows build as-is."""

    def _request(self, url: str, payload: dict, headers: dict) -> urllib.request.Request:
        data = json.dumps(payload).encode("utf-8")
        return urllib.request.Request(url, data=data, method="POST",
                                      headers={"Content-Type": "application/json", "User-Agent": USER_AGENT, **headers})

    def post(self, url: str, payload: dict, headers: dict, timeout: float) -> HttpResponse:
        request = self._request(url, payload, headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read().decode("utf-8", errors="replace")
                return HttpResponse(status=int(getattr(response, "status", 200)), body=body,
                                    headers={str(k).lower(): v for k, v in dict(response.headers).items()})
        except urllib.error.HTTPError as exc:  # a real answer, just not a happy one
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            return HttpResponse(status=int(exc.code), body=body,
                                headers={str(k).lower(): v for k, v in dict(exc.headers or {}).items()})
        except (socket.timeout, TimeoutError) as exc:
            raise TransportError(TIMEOUT, f"timed out after {timeout:g}s") from exc
        except urllib.error.URLError as exc:
            reason = str(getattr(exc, "reason", exc))
            lowered = reason.lower()
            if "connection refused" in lowered:
                kind = REFUSED
            elif "timed out" in lowered:
                kind = TIMEOUT
            else:
                kind = NETWORK
            raise TransportError(kind, f"network error: {reason[:200]}") from exc
        except Exception as exc:  # malformed URL, TLS failure, connection reset
            raise TransportError(NETWORK, f"{type(exc).__name__}: {str(exc)[:200]}") from exc

    def stream(self, url: str, payload: dict, headers: dict, timeout: float) -> Iterator[str]:
        request = self._request(url, payload, headers)
        try:
            response = urllib.request.urlopen(request, timeout=timeout)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            raise TransportError(NETWORK, f"HTTP {exc.code}: {body[:200]}") from exc
        except (socket.timeout, TimeoutError) as exc:
            raise TransportError(TIMEOUT, f"timed out after {timeout:g}s") from exc
        except Exception as exc:
            raise TransportError(NETWORK, f"{type(exc).__name__}: {str(exc)[:200]}") from exc
        with response:
            for raw in response:
                yield raw.decode("utf-8", errors="replace").rstrip("\r\n")
