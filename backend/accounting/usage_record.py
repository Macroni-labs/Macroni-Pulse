"""Token accounting: typed usage records.

Every field is optional because not every model provider exposes every metric.
Missing data is represented explicitly as ``None`` -- it is never fabricated.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class UsageRecord:
    """Measured usage for a single model call / agent turn."""

    # Identity
    run_id: str
    agent_id: str
    model: str
    provider: str  # "anthropic" | "openai" | ...

    # Timing
    started_at: datetime | None = None
    ended_at: datetime | None = None
    execution_time_s: float | None = None

    # Token counts (None = provider did not expose / not measured)
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    total_tokens: int | None = None

    # Cost (USD); None = cannot be computed (missing tokens or no price)
    api_cost_usd: float | None = None

    # Agent-level bookkeeping
    tool_calls: int = 0
    files_inspected: int = 0
    files_changed: int = 0
    code_additions: int = 0
    code_deletions: int = 0
    tests_passed: int | None = None
    existing_code_reused: bool = False
    context_reuse_rate: float | None = None  # 0.0-1.0, None = not measured

    metadata: dict[str, Any] = field(default_factory=dict)

    def total_tokens_computed(self) -> int | None:
        """Best-effort total: use provider total if present, else sum parts."""
        if self.total_tokens is not None:
            return self.total_tokens
        parts = [self.input_tokens, self.output_tokens, self.cached_input_tokens]
        if all(p is None for p in parts):
            return None
        return sum(p or 0 for p in parts)
