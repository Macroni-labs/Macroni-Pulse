"""Benchmark results package.

- :mod:`benchmark.results.comparison` — savings formulas, per-task comparison,
  aggregate summary, reproducible report generation.
"""

from .comparison import (
    BenchmarkSummary,
    TaskComparison,
    benchmark_report,
    build_summary,
    compare_pair,
    cost_savings_pct,
    token_savings_pct,
    write_report,
)

__all__ = [
    "BenchmarkSummary",
    "TaskComparison",
    "benchmark_report",
    "build_summary",
    "compare_pair",
    "cost_savings_pct",
    "token_savings_pct",
    "write_report",
]
