"""Adapters for the OpenAI-compatible and Anthropic APIs the engine already supported.

They keep working through the same manager and the same neutral interface, so a deployment that has only an
OpenAI, OpenRouter, Groq, Ollama or Anthropic key is not locked out of failover - Gemini still wins when it is
configured, and these can serve as the fallback instead of Groq.
"""
from __future__ import annotations

from ..capabilities import Capabilities
from ..errors import BAD_RESPONSE, ProviderError
from .base import BaseProvider, ModelRequest, ModelResponse, Usage


class OpenAICompatProvider(BaseProvider):
    """Chat-completions API: OpenAI, OpenRouter, Groq, Ollama, LM Studio and anything else that speaks it."""

    name = "openai_compatible"
    default_base_url = "https://api.openai.com/v1"
    capabilities = Capabilities(text=True, structured_json=True, vision=True, tool_calling=True, streaming=True,
                                search_grounding=False, web_search=False)

    def _url(self) -> str:
        return f"{self.cfg.base_url.rstrip('/')}/chat/completions"

    def build_payload(self, request: ModelRequest) -> dict:
        messages: list[dict] = []
        if request.system:
            messages.append({"role": "system", "content": request.system})
        for message in request.history:
            messages.append({"role": "assistant" if message.get("role") == "assistant" else "user",
                             "content": str(message.get("text") or "")})
        content: object = request.user
        if request.images:
            parts = [{"type": "text", "text": request.user}]
            for image in request.images:
                url = image.get("url") or f"data:{image.get('mime_type') or 'image/png'};base64,{image.get('data_b64', '')}"
                parts.append({"type": "image_url", "image_url": {"url": url}})
            content = parts
        messages.append({"role": "user", "content": content})
        payload: dict = {"model": request.model or self.cfg.model, "messages": messages,
                         "temperature": request.temperature if request.temperature is not None
                         else (self.cfg.temperature if self.cfg.temperature is not None else 0.3),
                         "max_tokens": request.max_tokens or self.cfg.max_output_tokens}
        if request.json_mode or request.json_schema:
            payload["response_format"] = {"type": "json_object"}
        if request.tools:
            payload["tools"] = [{"type": "function", "function": t} for t in request.tools]
            payload["tool_choice"] = request.tool_choice or "auto"
        return payload

    def parse_reply(self, data: dict, model: str) -> ModelResponse:
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError(self.name, BAD_RESPONSE, "the reply carried no choices")
        message = (choices[0] or {}).get("message") or {}
        text = message.get("content")
        if isinstance(text, list):
            text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
        text = str(text or "")
        tool_calls = []
        for call in message.get("tool_calls") or []:
            function = (call or {}).get("function") or {}
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                try:
                    import json
                    arguments = json.loads(arguments or "{}")
                except ValueError:
                    arguments = {"_raw": arguments}
            tool_calls.append({"name": str(function.get("name") or ""), "arguments": arguments or {}})
        if not text and not tool_calls:
            raise ProviderError(self.name, BAD_RESPONSE, "the reply carried no text")
        usage_raw = data.get("usage") or {}
        return ModelResponse(text=text, provider=self.name, model=model, tool_calls=tool_calls,
                             usage=Usage(int(usage_raw.get("prompt_tokens") or 0),
                                         int(usage_raw.get("completion_tokens") or 0)),
                             finish_reason=str((choices[0] or {}).get("finish_reason") or ""))

    def _complete(self, request: ModelRequest) -> ModelResponse:
        model = request.model or self.cfg.model
        headers = {"Authorization": f"Bearer {self.cfg.api_key}"} if self.cfg.api_key else {}
        response = self._post(self._url(), self.build_payload(request), headers)
        return self.parse_reply(self._json(response), model)


class AnthropicProvider(BaseProvider):
    name = "anthropic"
    default_base_url = "https://api.anthropic.com/v1"
    capabilities = Capabilities(text=True, structured_json=True, vision=True, tool_calling=True, streaming=True,
                                search_grounding=False, web_search=False)

    def _url(self) -> str:
        return f"{self.cfg.base_url.rstrip('/')}/messages"

    def _complete(self, request: ModelRequest) -> ModelResponse:
        model = request.model or self.cfg.model
        content: list[dict] = []
        if request.user:
            content.append({"type": "text", "text": request.user})
        for image in request.images:
            if image.get("data_b64"):
                content.append({"type": "image", "source": {"type": "base64",
                                                            "media_type": image.get("mime_type") or "image/png",
                                                            "data": image["data_b64"]}})
        payload: dict = {"model": model, "max_tokens": request.max_tokens or self.cfg.max_output_tokens,
                         "temperature": request.temperature if request.temperature is not None
                         else (self.cfg.temperature if self.cfg.temperature is not None else 0.3),
                         "messages": [{"role": "user", "content": content or request.user}]}
        if request.system:
            payload["system"] = request.system
        if request.tools:
            payload["tools"] = [{"name": str(t.get("name") or ""), "description": str(t.get("description") or ""),
                                 "input_schema": t.get("parameters") or {"type": "object", "properties": {}}}
                                for t in request.tools]
        response = self._post(self._url(), payload,
                              {"x-api-key": self.cfg.api_key, "anthropic-version": "2023-06-01"})
        data = self._json(response)
        blocks = data.get("content") or []
        text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
        tool_calls = [{"name": str(b.get("name") or ""), "arguments": b.get("input") or {}}
                      for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"]
        if not text and not tool_calls:
            raise ProviderError(self.name, BAD_RESPONSE, "the reply carried no text")
        usage_raw = data.get("usage") or {}
        return ModelResponse(text=text, provider=self.name, model=model, tool_calls=tool_calls,
                             usage=Usage(int(usage_raw.get("input_tokens") or 0),
                                         int(usage_raw.get("output_tokens") or 0)),
                             finish_reason=str(data.get("stop_reason") or ""))
