"""Token meter: accumulates usage records and computes totals."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .cost import compute_cost
from .usage_record import UsageRecord


@dataclass
class TokenMeter:
    """Accumulates :class:`UsageRecord`s and computes aggregate metrics."""

    records: list[UsageRecord] = field(default_factory=list)

    def add(self, record: UsageRecord) -> None:
        self.records.append(record)

    def total_input_tokens(self) -> int | None:
        values = [r.input_tokens for r in self.records if r.input_tokens is not None]
        return sum(values) if values else None

    def total_output_tokens(self) -> int | None:
        values = [r.output_tokens for r in self.records if r.output_tokens is not None]
        return sum(values) if values else None

    def total_cached_input_tokens(self) -> int | None:
        values = [r.cached_input_tokens for r in self.records if r.cached_input_tokens is not None]
        return sum(values) if values else None

    def total_tokens(self) -> int | None:
        computed = [r.total_tokens_computed() for r in self.records]
        present = [c for c in computed if c is not None]
        return sum(present) if present else None

    def total_cost_usd(self) -> float | None:
        costs = [r.api_cost_usd for r in self.records if r.api_cost_usd is not None]
        return round(sum(costs), 6) if costs else None

    def total_execution_time_s(self) -> float | None:
        values = [r.execution_time_s for r in self.records if r.execution_time_s is not None]
        return round(sum(values), 3) if values else None

    def total_tool_calls(self) -> int:
        return sum(r.tool_calls for r in self.records)

    def total_files_inspected(self) -> int:
        return sum(r.files_inspected for r in self.records)

    def total_files_changed(self) -> int:
        return sum(r.files_changed for r in self.records)

    def total_code_additions(self) -> int:
        return sum(r.code_additions for r in self.records)

    def total_code_deletions(self) -> int:
        return sum(r.code_deletions for r in self.records)

    def total_tests_passed(self) -> int | None:
        values = [r.tests_passed for r in self.records if r.tests_passed is not None]
        return sum(values) if values else None

    def reused_count(self) -> int:
        return sum(1 for r in self.records if r.existing_code_reused)

    def avg_context_reuse_rate(self) -> float | None:
        values = [r.context_reuse_rate for r in self.records if r.context_reuse_rate is not None]
        return round(sum(values) / len(values), 4) if values else None

    def summary(self) -> dict[str, Any]:
        return {
            "total_input_tokens": self.total_input_tokens(),
            "total_output_tokens": self.total_output_tokens(),
            "total_cached_input_tokens": self.total_cached_input_tokens(),
            "total_tokens": self.total_tokens(),
            "total_cost_usd": self.total_cost_usd(),
            "total_execution_time_s": self.total_execution_time_s(),
            "total_tool_calls": self.total_tool_calls(),
            "total_files_inspected": self.total_files_inspected(),
            "total_files_changed": self.total_files_changed(),
            "total_code_additions": self.total_code_additions(),
            "total_code_deletions": self.total_code_deletions(),
            "total_tests_passed": self.total_tests_passed(),
            "existing_code_reused_count": self.reused_count(),
            "avg_context_reuse_rate": self.avg_context_reuse_rate(),
            "record_count": len(self.records),
        }
