"""Tests for quality evaluation and benchmark comparison."""

from __future__ import annotations

from evaluation.quality import (
    QUALITY_ACCEPTANCE_THRESHOLD,
    compare_quality,
    evaluate_task_output,
)
from benchmark.results.comparison import (
    BenchmarkSummary,
    TaskComparison,
    benchmark_report,
    build_summary,
    compare_pair,
    cost_savings_pct,
    token_savings_pct,
)


# --------------------------------------------------------------------------- #
# quality gate
# --------------------------------------------------------------------------- #
def test_evaluate_task_output_passes_good_output():
    qr = evaluate_task_output(
        task_id="T02", condition="meko-optimized",
        output="calculate_discount rejects negative price and discounts outside 0-100 with ValueError",
        quality_criteria=["rejects negative price", "rejects discount > 100", "raises ValueError"],
        tests_passed=5, tests_total=5,
    )
    assert qr.passed is True
    assert qr.overall_score >= QUALITY_ACCEPTANCE_THRESHOLD
    assert qr.quality_acceptable is True
    assert {d.name for d in qr.dimensions} == {
        "correctness", "completeness", "security", "tests", "code_quality",
    }


def test_evaluate_task_output_fails_poor_output():
    qr = evaluate_task_output(
        task_id="T02",
        condition="baseline",
        output="unrelated text",
        quality_criteria=["rejects negative price", "raises ValueError"],
        tests_passed=0,
        tests_total=5,
    )
    assert qr.passed is False
    assert qr.overall_score < QUALITY_ACCEPTANCE_THRESHOLD


def test_compare_quality_acceptable():
    baseline = evaluate_task_output(
        task_id="T01", condition="baseline", output="good output",
        tests_passed=5, tests_total=5,
    )
    optimized = evaluate_task_output(
        task_id="T01", condition="meko-optimized", output="good output",
        tests_passed=5, tests_total=5,
    )
    c = compare_quality(baseline, optimized)
    assert c["materially_worse"] is False
    assert c["optimized_acceptable"] is True
    assert "acceptable" in c["verdict"]


def test_compare_quality_materially_worse():
    baseline = evaluate_task_output(
        task_id="T01", condition="baseline", output="a complete correct implementation",
        tests_passed=5, tests_total=5,
    )
    optimized = evaluate_task_output(
        task_id="T01", condition="meko-optimized", output="x",
        tests_passed=0, tests_total=5,
    )
    c = compare_quality(baseline, optimized)
    assert c["materially_worse"] is True
    assert c["optimized_acceptable"] is False
    assert "NOT acceptable" in c["verdict"]


# --------------------------------------------------------------------------- #
# savings formulas
# --------------------------------------------------------------------------- #
def test_token_savings_formula():
    assert token_savings_pct(1000, 700) == 30.0
    assert token_savings_pct(1000, 1000) == 0.0
    assert token_savings_pct(1000, 1200) == -20.0  # optimized uses more
    assert token_savings_pct(0, 700) is None
    assert token_savings_pct(None, 700) is None
    assert token_savings_pct(1000, None) is None


def test_cost_savings_formula():
    assert cost_savings_pct(10.0, 7.0) == 30.0
    assert cost_savings_pct(0.0, 7.0) is None


# --------------------------------------------------------------------------- #
# compare_pair
# --------------------------------------------------------------------------- #
def test_compare_pair_basic():
    pair = compare_pair(
        task_id="T02",
        baseline={"tokens": 1000, "cost": 0.01, "latency_s": 10.0, "quality": 0.9, "passed": True, "failed": False},
        optimized={"tokens": 700, "cost": 0.007, "latency_s": 8.0, "quality": 0.88, "passed": True, "failed": False,
                   "quality_acceptable": True},
    )
    assert pair.task_id == "T02"
    assert pair.token_savings_pct == 30.0
    assert pair.cost_savings_pct == 30.0
    assert pair.quality_acceptable is True
    assert pair.baseline_passed is True
    assert pair.optimized_passed is True


def test_compare_pair_failed_included():
    pair = compare_pair(
        task_id="T09",
        baseline={"tokens": 1000, "cost": 0.01, "quality": 0.9, "passed": True, "failed": False},
        optimized={"tokens": None, "cost": None, "quality": None, "passed": False, "failed": True},
    )
    assert pair.token_savings_pct is None
    assert pair.cost_savings_pct is None
    assert pair.optimized_failed is True
    assert pair.optimized_passed is False


# --------------------------------------------------------------------------- #
# build_summary
# --------------------------------------------------------------------------- #
def test_build_summary_mean_median_spread():
    pairs = [
        compare_pair(
            task_id="T01",
            baseline={"tokens": 1000, "cost": 0.01, "quality": 0.9, "passed": True, "failed": False},
            optimized={"tokens": 700, "cost": 0.007, "quality": 0.88, "passed": True, "failed": False,
                       "quality_acceptable": True},
        ),
        compare_pair(
            task_id="T02",
            baseline={"tokens": 800, "cost": 0.008, "quality": 0.85, "passed": True, "failed": False},
            optimized={"tokens": 400, "cost": 0.004, "quality": 0.82, "passed": True, "failed": False,
                       "quality_acceptable": True},
        ),
        compare_pair(
            task_id="T03",
            baseline={"tokens": 1200, "cost": 0.012, "quality": 0.9, "passed": False, "failed": True},
            optimized={"tokens": 1200, "cost": 0.012, "quality": 0.9, "passed": False, "failed": True},
        ),
    ]
    summary = build_summary(pairs)
    assert summary.total_pairs == 3
    assert summary.completed_pairs == 2
    assert summary.failed_pairs == 1
    # mean of 30.0 (T01), 50.0 (T02), 0.0 (T03 failed but included per spec)
    assert summary.mean_token_savings_pct == 26.67
    assert summary.median_token_savings_pct == 30.0
    assert summary.token_savings_spread["min"] == 0.0
    assert summary.token_savings_spread["max"] == 50.0
    assert summary.total_baseline_tokens == 3000
    assert summary.total_optimized_tokens == 2300
    # overall cost savings from totals: (0.03 - 0.023) / 0.03 = 23.33%
    assert summary.overall_cost_savings_pct == 23.33
    assert summary.quality_acceptable_pairs == 3


def test_build_summary_no_usable_data():
    summary = build_summary([])
    assert summary.total_pairs == 0
    assert summary.mean_token_savings_pct is None
    assert summary.median_token_savings_pct is None


# --------------------------------------------------------------------------- #
# benchmark_report
# --------------------------------------------------------------------------- #
def test_benchmark_report_structure():
    pairs = [
        compare_pair(
            task_id="T01",
            baseline={"tokens": 1000, "cost": 0.01, "quality": 0.9, "passed": True, "failed": False},
            optimized={"tokens": 700, "cost": 0.007, "quality": 0.88, "passed": True, "failed": False,
                       "quality_acceptable": True},
        ),
    ]
    report = benchmark_report(
        title="ContextCon 2027 Benchmark",
        provider="anthropic",
        model="claude-sonnet-5-6",
        pairs=pairs,
        notes="10 matched pairs",
    )
    assert report["title"] == "ContextCon 2027 Benchmark"
    assert report["provider"] == "anthropic"
    assert report["model"] == "claude-sonnet-5-6"
    assert "token_savings_formula" in report
    assert "cost_savings_formula" in report
    assert report["summary"]["total_pairs"] == 1
    assert len(report["summary"]["per_task"]) == 1


def test_write_report_roundtrip(tmp_path):
    pairs = [compare_pair(
        task_id="T01",
        baseline={"tokens": 1000, "cost": 0.01, "quality": 0.9, "passed": True, "failed": False},
        optimized={"tokens": 700, "cost": 0.007, "quality": 0.88, "passed": True, "failed": False,
                   "quality_acceptable": True},
    )]
    report = benchmark_report(
        title="t", provider="anthropic", model="claude-sonnet-5-6", pairs=pairs
    )
    p = tmp_path / "report.json"
    from benchmark.results.comparison import write_report
    write_report(str(p), report)
    import json
    data = json.loads(p.read_text())
    assert data["title"] == "t"
    assert data["summary"]["total_pairs"] == 1
