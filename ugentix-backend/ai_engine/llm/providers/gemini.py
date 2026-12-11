"""Google Gemini adapter (official Generative Language API, REST v1beta).

What it uses from the official API:

* ``models/{model}:generateContent`` and ``:streamGenerateContent?alt=sse`` - text, structured JSON
  (``responseMimeType`` / ``responseSchema``), vision (``inline_data`` parts), function calling
  (``functionDeclarations``) and Google Search grounding (``tools: [{"google_search": {}}]``);
* ``usageMetadata`` for token counts and ``groundingMetadata`` for the sources a grounded answer came from;
* the ``x-goog-api-key`` header, so the key never appears in a URL, a log line or an exception.

Every failure is normalized: HTTP 429 becomes ``rate_limit`` or ``quota_exhausted`` depending on what the body
says, 401/403 becomes ``auth``, 5xx becomes ``server``, and a reply with no usable content becomes ``bad_response``.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Iterator

from ..capabilities import Capabilities
from ..errors import BAD_RESPONSE, ProviderError
from .base import BaseProvider, ModelRequest, ModelResponse, Usage

#: Keys Gemini's responseSchema understands. Anything else in a caller's JSON Schema is dropped, not sent.
_SCHEMA_KEYS = ("type", "format", "description", "nullable", "enum", "items", "properties", "required",
                "minItems", "maxItems", "minimum", "maximum", "title", "example", "propertyOrdering")


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _clean_schema(schema: dict | None) -> dict | None:
    if not isinstance(schema, dict):
        return None
    out = {k: v for k, v in schema.items() if k in _SCHEMA_KEYS}
    if "type" in out:
        out["type"] = str(out["type"]).upper()
    if isinstance(out.get("properties"), dict):
        out["properties"] = {name: _clean_schema(sub) for name, sub in out["properties"].items()}
    if isinstance(out.get("items"), dict):
        out["items"] = _clean_schema(out["items"])
    return out


def _declaration(tool: dict) -> dict:
    out = {"name": str(tool.get("name") or "")[:64],
           "description": str(tool.get("description") or "")[:1024]}
    parameters = _clean_schema(tool.get("parameters"))
    if parameters:
        out["parameters"] = parameters
    return out


def _usage(meta: dict) -> Usage:
    return Usage(prompt_tokens=int(meta.get("promptTokenCount") or 0),
                 completion_tokens=int(meta.get("candidatesTokenCount") or 0))


def _citations(meta: dict) -> list[dict]:
    """The sources a grounded answer used: URI, title and the sentence they support."""
    chunks = meta.get("groundingChunks") or []
    supports = meta.get("groundingSupports") or []
    retrieved_at = _now_iso()
    out: list[dict] = []
    seen: set[str] = set()
    for index, chunk in enumerate(chunks):
        web = (chunk or {}).get("web") or {}
        uri = str(web.get("uri") or "").strip()
        if not uri.startswith(("http://", "https://")) or uri in seen:
            continue
        snippet = ""
        for support in supports:
            if index in (support.get("groundingChunkIndices") or []):
                snippet = str((support.get("segment") or {}).get("text") or "")[:400]
                break
        seen.add(uri)
        out.append({"title": str(web.get("title") or "")[:200], "url": uri, "snippet": snippet,
                    "retrieved_at": retrieved_at, "provider": "gemini"})
    return out


class GeminiProvider(BaseProvider):
    name = "gemini"
    default_base_url = "https://generativelanguage.googleapis.com/v1beta"
    search_feature = "search_grounding"
    capabilities = Capabilities(text=True, structured_json=True, vision=True, tool_calling=True, streaming=True,
                                search_grounding=True, web_search=False)

    # --- request building ---------------------------------------------------------------------------------
    def _url(self, model: str, action: str) -> str:
        return f"{self.cfg.base_url.rstrip('/')}/models/{model}:{action}"

    def _headers(self) -> dict:
        return {"x-goog-api-key": self.cfg.api_key}

    def build_payload(self, request: ModelRequest) -> dict:
        contents: list[dict] = []
        for message in request.history:
            role = "model" if str(message.get("role")) in ("assistant", "model") else "user"
            text = str(message.get("text") or "")
            if text:
                contents.append({"role": role, "parts": [{"text": text}]})
        parts: list[dict] = []
        if request.user:
            parts.append({"text": request.user})
        for image in request.images:
            if image.get("data_b64"):
                parts.append({"inline_data": {"mime_type": image.get("mime_type") or "image/png",
                                              "data": image["data_b64"]}})
        if not parts:
            parts = [{"text": ""}]
        contents.append({"role": "user", "parts": parts})
        generation: dict = {"temperature": request.temperature if request.temperature is not None
                            else (self.cfg.temperature if self.cfg.temperature is not None else 0.3),
                            "maxOutputTokens": request.max_tokens or self.cfg.max_output_tokens}
        if request.json_mode or request.json_schema:
            generation["responseMimeType"] = "application/json"
        schema = _clean_schema(request.json_schema)
        if schema:
            generation["responseSchema"] = schema
        payload: dict = {"contents": contents, "generationConfig": generation}
        if request.system:
            payload["systemInstruction"] = {"parts": [{"text": request.system}]}
        tools: list[dict] = []
        if request.tools:
            tools.append({"functionDeclarations": [_declaration(t) for t in request.tools]})
        if request.search:
            tools.append({"google_search": {}})
        if tools:
            payload["tools"] = tools
            if request.tools and request.tool_choice == "required":
                payload["toolConfig"] = {"functionCallingConfig": {"mode": "ANY"}}
        return payload

    # --- parsing ------------------------------------------------------------------------------------------
    def parse_reply(self, data: dict, model: str) -> ModelResponse:
        candidates = data.get("candidates") or []
        block_reason = str((data.get("promptFeedback") or {}).get("blockReason") or "")
        if not candidates:
            if block_reason:
                raise ProviderError(self.name, BAD_RESPONSE, f"the prompt was blocked ({block_reason})",
                                    detail={"block_reason": block_reason})
            raise ProviderError(self.name, BAD_RESPONSE, "the reply carried no candidates")
        candidate = candidates[0]
        parts = ((candidate.get("content") or {}).get("parts") or [])
        text = "".join(p.get("text", "") for p in parts if isinstance(p.get("text"), str))
        tool_calls = []
        for part in parts:
            call = part.get("functionCall")
            if isinstance(call, dict):
                tool_calls.append({"name": str(call.get("name") or ""), "arguments": call.get("args") or {}})
        finish = str(candidate.get("finishReason") or "")
        if not text and not tool_calls:
            raise ProviderError(self.name, BAD_RESPONSE,
                                f"the reply carried no text (finishReason={finish or 'unknown'})",
                                detail={"finish_reason": finish})
        citations = _citations(candidate.get("groundingMetadata") or {})
        return ModelResponse(text=text, provider=self.name, model=model, usage=_usage(data.get("usageMetadata") or {}),
                             tool_calls=tool_calls, citations=citations, finish_reason=finish,
                             raw_meta={"grounded": bool(citations), "block_reason": block_reason,
                                       "grounding_queries": list((candidate.get("groundingMetadata") or {})
                                                                 .get("webSearchQueries") or [])})

    # --- provider contract --------------------------------------------------------------------------------
    def _complete(self, request: ModelRequest) -> ModelResponse:
        model = request.model or self.cfg.model
        response = self._post(self._url(model, "generateContent"), self.build_payload(request), self._headers())
        return self.parse_reply(self._json(response), model)

    def stream(self, request: ModelRequest) -> Iterator[str]:
        model = request.model or self.cfg.model
        url = self._url(model, "streamGenerateContent") + "?alt=sse"
        try:
            lines = self._transport.stream(url, self.build_payload(request), self._headers(), self.cfg.timeout_s)
        except Exception as exc:  # normalized below by the caller's error handling
            raise ProviderError(self.name, BAD_RESPONSE, f"streaming failed: {str(exc)[:200]}") from exc
        for line in lines:
            if not line.startswith("data:"):
                continue
            chunk = line[5:].strip()
            if not chunk or chunk == "[DONE]":
                continue
            try:
                payload = json.loads(chunk)
            except ValueError:
                continue
            for part in (((payload.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []):
                if isinstance(part.get("text"), str) and part["text"]:
                    yield part["text"]

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        """Google Search grounding: the sources Gemini actually read, with their URLs and a retrieval time."""
        request = ModelRequest(
            system=("You are a research assistant. Search the web and answer with the few facts that matter, "
                    "naming the pages you used."),
            user=str(query), search=True, temperature=0.0, max_tokens=512,
            metadata={"purpose": "search_grounding"})
        response = self.complete(request)
        return response.citations[: max(1, int(max_results))]
