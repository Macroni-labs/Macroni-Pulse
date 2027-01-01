"""Provider model pricing (USD per 1,000 tokens).

Prices are reference values for cost estimation. A model not present in this
table yields ``api_cost_usd = None`` (missing data represented explicitly,
never fabricated). Prices should be refreshed from each provider's pricing page
before a competition submission.

Source: provider public pricing (Anthropic & OpenAI), as of build time.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPrice:
    input_per_1k: float  # USD per 1,000 input tokens
    output_per_1k: float  # USD per 1,000 output tokens
    cached_input_per_1k: float | None = None  # USD per 1,000 cached input tokens


# provider -> model -> price
PRICING: dict[str, dict[str, ModelPrice]] = {
    "anthropic": {
        "claude-opus-5-6": ModelPrice(input_per_1k=15.00, output_per_1k=75.00),
        "claude-sonnet-5-6": ModelPrice(input_per_1k=3.00, output_per_1k=15.00),
        "claude-haiku-5-5": ModelPrice(input_per_1k=0.80, output_per_1k=4.00),
        "claude-fable-5-2": ModelPrice(input_per_1k=1.00, output_per_1k=5.00),
        # legacy/aliases
        "claude-3-opus": ModelPrice(input_per_1k=15.00, output_per_1k=75.00),
        "claude-3-sonnet": ModelPrice(input_per_1k=3.00, output_per_1k=15.00),
        "claude-3-haiku": ModelPrice(input_per_1k=0.25, output_per_1k=1.25),
    },
    "openai": {
        "gpt-5": ModelPrice(input_per_1k=1.25, output_per_1k=10.00),
        "gpt-5-mini": ModelPrice(input_per_1k=0.25, output_per_1k=2.00),
        "gpt-4o": ModelPrice(input_per_1k=2.50, output_per_1k=10.00),
        "gpt-4o-mini": ModelPrice(input_per_1k=0.15, output_per_1k=0.60),
    },
}


def price_for(provider: str, model: str) -> ModelPrice | None:
    return PRICING.get(provider, {}).get(model)


def compute_cost(
    provider: str,
    model: str,
    *,
    input_tokens: int | None,
    output_tokens: int | None,
    cached_input_tokens: int | None = None,
) -> float | None:
    """Compute API cost in USD, or ``None`` if it cannot be determined."""
    price = price_for(provider, model)
    if price is None:
        return None
    if input_tokens is None and output_tokens is None:
        return None
    inp = input_tokens or 0
    out = output_tokens or 0
    cached = cached_input_tokens or 0
    cost = (inp / 1000.0) * price.input_per_1k
    cost += (out / 1000.0) * price.output_per_1k
    if price.cached_input_per_1k is not None and cached:
        cost += (cached / 1000.0) * price.cached_input_per_1k
    return round(cost, 6)
