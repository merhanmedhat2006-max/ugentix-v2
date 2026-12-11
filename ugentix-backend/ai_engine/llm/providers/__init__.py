"""Provider adapters and the registry that builds them from configuration.

One name per provider, one class behind it. Nothing in this package reads the environment: the caller (the
manager) decides which providers exist, so a test can assemble any combination without touching global state.
"""
from __future__ import annotations

from .base import BaseProvider, ModelRequest, ModelResponse, ProviderConfig, Usage
from .compat import AnthropicProvider, OpenAICompatProvider
from .gemini import GeminiProvider
from .groq import GroqProvider

PROVIDER_CLASSES: dict[str, type[BaseProvider]] = {
    "gemini": GeminiProvider,
    "groq": GroqProvider,
    "openai": OpenAICompatProvider,
    "openai_compatible": OpenAICompatProvider,
    "anthropic": AnthropicProvider,
}


def provider_names() -> list[str]:
    return sorted(PROVIDER_CLASSES)


def build_provider(config: ProviderConfig, transport=None) -> BaseProvider:
    """One adapter for one configuration. Unknown names are a programming error, not a runtime fallback."""
    try:
        cls = PROVIDER_CLASSES[config.name]
    except KeyError as exc:
        raise ValueError(f"unknown LLM provider {config.name!r}; known: {', '.join(provider_names())}") from exc
    return cls(config, transport=transport)


__all__ = ["BaseProvider", "ModelRequest", "ModelResponse", "ProviderConfig", "Usage", "PROVIDER_CLASSES",
           "build_provider", "provider_names", "GeminiProvider", "GroqProvider", "OpenAICompatProvider",
           "AnthropicProvider"]
