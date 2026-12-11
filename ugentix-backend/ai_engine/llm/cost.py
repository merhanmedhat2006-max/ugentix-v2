"""Token accounting and API cost estimates.

Prices are read from the environment and nothing else. A provider with no configured price reports ``None`` for
cost rather than a number this code made up: the dashboard shows "not configured" until the operator sets the two
variables, because a wrong cost on a dashboard is worse than a missing one.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping

PRICE_ENV = {
    "gemini": ("GEMINI_PRICE_INPUT_PER_MTOK", "GEMINI_PRICE_OUTPUT_PER_MTOK"),
    "groq": ("GROQ_PRICE_INPUT_PER_MTOK", "GROQ_PRICE_OUTPUT_PER_MTOK"),
    "openai": ("OPENAI_PRICE_INPUT_PER_MTOK", "OPENAI_PRICE_OUTPUT_PER_MTOK"),
    "anthropic": ("ANTHROPIC_PRICE_INPUT_PER_MTOK", "ANTHROPIC_PRICE_OUTPUT_PER_MTOK"),
}


@dataclass(frozen=True)
class Price:
    input_per_mtok: float
    output_per_mtok: float
    source: str = "env"

    def cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (max(0, prompt_tokens) / 1_000_000.0) * self.input_per_mtok + \
               (max(0, completion_tokens) / 1_000_000.0) * self.output_per_mtok

    def as_dict(self) -> dict:
        return {"input_per_mtok": self.input_per_mtok, "output_per_mtok": self.output_per_mtok, "source": self.source}


def prices_from_env(env: Mapping[str, str] | None = None) -> dict[str, Price]:
    env = os.environ if env is None else env
    out: dict[str, Price] = {}
    for provider, (in_var, out_var) in PRICE_ENV.items():
        try:
            raw_in, raw_out = env.get(in_var), env.get(out_var)
            if raw_in in (None, "") or raw_out in (None, ""):
                continue
            price = Price(float(raw_in), float(raw_out))
        except (TypeError, ValueError):
            continue
        if price.input_per_mtok < 0 or price.output_per_mtok < 0:
            continue
        out[provider] = price
    return out


@dataclass
class CostTracker:
    """Running tokens and cost per provider. One instance is shared by every manager of a process."""

    prices: dict[str, Price] = field(default_factory=prices_from_env)
    by_provider: dict[str, dict] = field(default_factory=dict)

    def record(self, provider: str, model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
        row = self.by_provider.setdefault(provider, {"provider": provider, "calls": 0, "prompt_tokens": 0,
                                                     "completion_tokens": 0, "cost_usd": 0.0, "models": []})
        row["calls"] += 1
        row["prompt_tokens"] += int(prompt_tokens or 0)
        row["completion_tokens"] += int(completion_tokens or 0)
        if model and model not in row["models"]:
            row["models"].append(model)
        price = self.prices.get(provider)
        if price is None:
            return None
        cost = price.cost(prompt_tokens, completion_tokens)
        row["cost_usd"] = round(float(row["cost_usd"]) + cost, 6)
        return cost

    def snapshot(self) -> dict:
        rows = [dict(r) for r in self.by_provider.values()]
        unpriced = sorted(p for p in self.by_provider if p not in self.prices)
        priced_rows = [r for r in rows if r["provider"] in self.prices]
        total = round(sum(float(r["cost_usd"]) for r in priced_rows), 6) if priced_rows else None
        return {
            "currency": "USD",
            "priced": bool(priced_rows) and not unpriced,
            "total_cost_usd": total,
            "unpriced_providers": unpriced,
            "note": ("set GEMINI_PRICE_INPUT_PER_MTOK / GEMINI_PRICE_OUTPUT_PER_MTOK (and the GROQ_ equivalents) "
                     "to get a cost estimate; tokens are counted either way" if unpriced or not priced_rows else ""),
            "by_provider": rows,
            "prices": {name: price.as_dict() for name, price in self.prices.items()},
        }
