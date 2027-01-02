"""Benchmark comparison engine.

Computes token/cost savings between baseline and Meko-optimized matched pairs:

    S = ((Baseline - Optimized) / Baseline) * 100
    C = ((Baseline Cost - Optimized Cost) / Baseline Cost) * 100

Calculated from raw run records (never averaging percentages without
explaining aggregation). Reports mean, median, spread, and per-task
comparisons. Failed/incomplete runs are included in the dataset.
"""

from __future__ import annotations

import json
import math
import statistics
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TaskComparison:
    task_id: str
    baseline_tokens: int | None
    optimized_tokens: int | None
    token_savings_pct: float | None
    baseline_cost: float | None
    optimized_cost: float | None
    cost_savings_pct: float | None
    baseline_latency_s: float | None
    optimized_latency_s: float | None
    baseline_quality: float | None
    optimized_quality: float | None
    quality_acceptable: bool
    baseline_passed: bool
    optimized_passed: bool
    baseline_failed: bool
    optimized_failed: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "baseline_tokens": self.baseline_tokens,
            "optimized_tokens": self.optimized_tokens,
            "token_savings_pct": self.token_savings_pct,
            "baseline_cost": self.baseline_cost,
            "optimized_cost": self.optimized_cost,
            "cost_savings_pct": self.cost_savings_pct,
            "baseline_latency_s": self.baseline_latency_s,
            "optimized_latency_s": self.optimized_latency_s,
            "baseline_quality": self.baseline_quality,
            "optimized_quality": self.optimized_quality,
            "quality_acceptable": self.quality_acceptable,
            "baseline_passed": self.baseline_passed,
            "optimized_passed": self.optimized_passed,
            "baseline_failed": self.baseline_failed,
            "optimized_failed": self.optimized_failed,
        }


@dataclass
class BenchmarkSummary:
    """Aggregate benchmark results across all matched pairs."""

    total_pairs: int
    completed_pairs: int
    failed_pairs: int
    mean_token_savings_pct: float | None
    median_token_savings_pct: float | None
    token_savings_spread: dict[str, float | None]  # min/max/std
    mean_cost_savings_pct: float | None
    median_cost_savings_pct: float | None
    cost_savings_spread: dict[str, float | None]
    mean_baseline_tokens: float | None
    mean_optimized_tokens: float | None
    total_baseline_tokens: int | None
    total_optimized_tokens: int | None
    total_baseline_cost: float | None
    total_optimized_cost: float | None
    overall_cost_savings_pct: float | None
    quality_acceptable_pairs: int
    per_task: list[TaskComparison] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_pairs": self.total_pairs,
            "completed_pairs": self.completed_pairs,
            "failed_pairs": self.failed_pairs,
            "mean_token_savings_pct": self.mean_token_savings_pct,
            "median_token_savings_pct": self.median_token_savings_pct,
            "token_savings_spread": self.token_savings_spread,
            "mean_cost_savings_pct": self.mean_cost_savings_pct,
            "median_cost_savings_pct": self.median_cost_savings_pct,
            "cost_savings_spread": self.cost_savings_spread,
            "mean_baseline_tokens": self.mean_baseline_tokens,
            "mean_optimized_tokens": self.mean_optimized_tokens,
            "total_baseline_tokens": self.total_baseline_tokens,
            "total_optimized_tokens": self.total_optimized_tokens,
            "total_baseline_cost": self.total_baseline_cost,
            "total_optimized_cost": self.total_optimized_cost,
            "overall_cost_savings_pct": self.overall_cost_savings_pct,
            "quality_acceptable_pairs": self.quality_acceptable_pairs,
            "per_task": [t.to_dict() for t in self.per_task],
        }


def token_savings_pct(baseline: float, optimized: float) -> float | None:
    """S = ((Baseline - Optimized) / Baseline) * 100. None if baseline unusable."""
    if baseline is None or baseline == 0:
        return None
    if optimized is None:
        return None
    return round(((baseline - optimized) / baseline) * 100, 2)


def cost_savings_pct(baseline: float, optimized: float) -> float | None:
    """C = ((Baseline Cost - Optimized Cost) / Baseline Cost) * 100."""
    if baseline is None or baseline == 0:
        return None
    if optimized is None:
        return None
    return round(((baseline - optimized) / baseline) * 100, 2)


def _spread(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"min": None, "max": None, "std": None, "mean": None, "median": None}
    return {
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "mean": round(statistics.mean(values), 2),
        "median": round(statistics.median(values), 2),
        "std": round(statistics.pstdev(values), 2) if len(values) > 1 else 0.0,
    }


def compare_pair(
    *,
    task_id: str,
    baseline: dict[str, Any],
    optimized: dict[str, Any],
) -> TaskComparison:
    """Compare one matched baseline/optimized pair.

    Each input dict carries: tokens, cost, latency_s, quality, passed, failed.
    """
    b_tokens = baseline.get("tokens")
    o_tokens = optimized.get("tokens")
    b_cost = baseline.get("cost")
    o_cost = optimized.get("cost")

    ts = token_savings_pct(b_tokens, o_tokens)
    cs = cost_savings_pct(b_cost, o_cost)

    return TaskComparison(
        task_id=task_id,
        baseline_tokens=b_tokens,
        optimized_tokens=o_tokens,
        token_savings_pct=ts,
        baseline_cost=b_cost,
        optimized_cost=o_cost,
        cost_savings_pct=cs,
        baseline_latency_s=baseline.get("latency_s"),
        optimized_latency_s=optimized.get("latency_s"),
        baseline_quality=baseline.get("quality"),
        optimized_quality=optimized.get("quality"),
        quality_acceptable=bool(optimized.get("quality_acceptable", True)),
        baseline_passed=bool(baseline.get("passed", False)),
        optimized_passed=bool(optimized.get("passed", False)),
        baseline_failed=bool(baseline.get("failed", False)),
        optimized_failed=bool(optimized.get("failed", False)),
    )


def build_summary(
    pairs: list[TaskComparison],
) -> BenchmarkSummary:
    """Aggregate matched pairs into a benchmark summary.

    Mean/median/spread computed over completed pairs with usable token data.
    Failed runs are included in the dataset (total_pairs counts them) but
    excluded from savings averages where tokens are None.
    """
    total_pairs = len(pairs)
    completed = sum(1 for p in pairs if not p.baseline_failed and not p.optimized_failed)
    failed = total_pairs - completed

    token_savings = [p.token_savings_pct for p in pairs if p.token_savings_pct is not None]
    cost_savings = [p.cost_savings_pct for p in pairs if p.cost_savings_pct is not None]
    b_toks = [p.baseline_tokens for p in pairs if p.baseline_tokens is not None]
    o_toks = [p.optimized_tokens for p in pairs if p.optimized_tokens is not None]
    b_costs = [p.baseline_cost for p in pairs if p.baseline_cost is not None]
    o_costs = [p.optimized_cost for p in pairs if p.optimized_cost is not None]

    total_b_cost = sum(b_costs) if b_costs else None
    total_o_cost = sum(o_costs) if o_costs else None
    overall_cs = None
    if total_b_cost and total_b_cost > 0 and total_o_cost is not None:
        overall_cs = round(((total_b_cost - total_o_cost) / total_b_cost) * 100, 2)

    quality_ok = sum(1 for p in pairs if p.quality_acceptable)

    return BenchmarkSummary(
        total_pairs=total_pairs,
        completed_pairs=completed,
        failed_pairs=failed,
        mean_token_savings_pct=round(statistics.mean(token_savings), 2) if token_savings else None,
        median_token_savings_pct=round(statistics.median(token_savings), 2) if token_savings else None,
        token_savings_spread=_spread(token_savings),
        mean_cost_savings_pct=round(statistics.mean(cost_savings), 2) if cost_savings else None,
        median_cost_savings_pct=round(statistics.median(cost_savings), 2) if cost_savings else None,
        cost_savings_spread=_spread(cost_savings),
        mean_baseline_tokens=round(statistics.mean(b_toks), 1) if b_toks else None,
        mean_optimized_tokens=round(statistics.mean(o_toks), 1) if o_toks else None,
        total_baseline_tokens=sum(b_toks) if b_toks else None,
        total_optimized_tokens=sum(o_toks) if o_toks else None,
        total_baseline_cost=round(total_b_cost, 6) if total_b_cost is not None else None,
        total_optimized_cost=round(total_o_cost, 6) if total_o_cost is not None else None,
        overall_cost_savings_pct=overall_cs,
        quality_acceptable_pairs=quality_ok,
        per_task=list(pairs),
    )


def benchmark_report(
    *,
    title: str,
    provider: str,
    model: str,
    pairs: list[TaskComparison],
    notes: str | None = None,
) -> dict[str, Any]:
    """Build a full reproducible benchmark report dict."""
    summary = build_summary(pairs)
    return {
        "title": title,
        "provider": provider,
        "model": model,
        "method": "matched baseline vs Meko-optimized pairs",
        "token_savings_formula": "S = ((Baseline Tokens - Optimized Tokens) / Baseline Tokens) * 100",
        "cost_savings_formula": "C = ((Baseline Cost - Optimized Cost) / Baseline Cost) * 100",
        "summary": summary.to_dict(),
        "notes": notes,
    }


def write_report(path: str, report: dict[str, Any]) -> None:
    """Write the benchmark report as JSON."""
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=str)
