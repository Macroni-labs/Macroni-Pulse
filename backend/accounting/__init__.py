"""Accounting package: token measurement and cost.

- :class:`UsageRecord` — typed, all fields optional (missing data = None).
- :class:`TokenMeter` — accumulates records, computes aggregates.
- :func:`compute_cost` / :data:`PRICING` — provider/model pricing (USD/1k tokens).

Missing provider metrics are represented explicitly as ``None``; nothing is
ever fabricated.
"""

from .cost import ModelPrice, PRICING, compute_cost, price_for
from .token_meter import TokenMeter
from .usage_record import UsageRecord

__all__ = [
    "UsageRecord",
    "TokenMeter",
    "ModelPrice",
    "PRICING",
    "compute_cost",
    "price_for",
]
