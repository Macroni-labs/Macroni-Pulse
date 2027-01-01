"""Tests for token accounting (usage records, cost, meter).

All offline: no provider SDK, no network, no API keys required.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from accounting.cost import compute_cost, price_for
from accounting.token_meter import TokenMeter
from accounting.usage_record import UsageRecord


def test_usage_record_total_computed_from_parts():
    r = UsageRecord(
        run_id="r1", agent_id="a1", model="claude-sonnet-5-6", provider="anthropic",
        input_tokens=100, output_tokens=50, cached_input_tokens=20,
    )
    assert r.total_tokens_computed() == 170


def test_usage_record_total_uses_provider_total_when_present():
    r = UsageRecord(
        run_id="r1", agent_id="a1", model="claude-sonnet-5-6", provider="anthropic",
        input_tokens=100, output_tokens=50, total_tokens=1000,
    )
    assert r.total_tokens_computed() == 1000


def test_usage_record_total_none_when_all_none():
    r = UsageRecord(run_id="r1", agent_id="a1", model="x", provider="p")
    assert r.total_tokens_computed() is None


def test_compute_cost_anthropic():
    cost = compute_cost("anthropic", "claude-sonnet-5-6", input_tokens=1000, output_tokens=500)
    # 1000/1000*3 + 500/1000*15 = 3 + 7.5 = 10.5
    assert cost == 10.5


def test_compute_cost_with_cached():
    cost = compute_cost(
        "anthropic", "claude-sonnet-5-6",
        input_tokens=1000, output_tokens=500, cached_input_tokens=2000,
    )
    # 3 + 7.5 + (2000/1000*3=6) => cached_input_per_1k for sonnet-5-6 is None!
    # So cached is ignored -> 10.5
    assert cost == 10.5


def test_compute_cost_unknown_model_returns_none():
    assert compute_cost("anthropic", "no-such-model", input_tokens=100, output_tokens=100) is None


def test_compute_cost_missing_tokens_returns_none():
    assert compute_cost("anthropic", "claude-sonnet-5-6", input_tokens=None, output_tokens=None) is None


def test_price_for_unknown_returns_none():
    assert price_for("anthropic", "nope") is None
    assert price_for("nope", "claude-sonnet-5-6") is None


def test_meter_empty_summary_all_none():
    m = TokenMeter()
    s = m.summary()
    assert s["total_input_tokens"] is None
    assert s["total_tokens"] is None
    assert s["total_cost_usd"] is None
    assert s["record_count"] == 0


def test_meter_aggregates():
    m = TokenMeter()
    m.add(UsageRecord(run_id="r1", agent_id="a1", model="claude-sonnet-5-6", provider="anthropic",
                      input_tokens=100, output_tokens=50, execution_time_s=1.0, tool_calls=3,
                      files_inspected=2, files_changed=1, code_additions=10, code_deletions=2,
                      tests_passed=5, existing_code_reused=True, context_reuse_rate=0.5))
    m.add(UsageRecord(run_id="r2", agent_id="a2", model="claude-sonnet-5-6", provider="anthropic",
                      input_tokens=200, output_tokens=100, execution_time_s=2.0, tool_calls=4,
                      files_inspected=3, files_changed=2, code_additions=20, code_deletions=5,
                      tests_passed=3, existing_code_reused=False, context_reuse_rate=0.8))
    s = m.summary()
    assert s["total_input_tokens"] == 300
    assert s["total_output_tokens"] == 150
    assert s["total_tokens"] == 450
    assert s["total_execution_time_s"] == 3.0
    assert s["total_tool_calls"] == 7
    assert s["total_files_inspected"] == 5
    assert s["total_files_changed"] == 3
    assert s["total_code_additions"] == 30
    assert s["total_code_deletions"] == 7
    assert s["total_tests_passed"] == 8
    assert s["existing_code_reused_count"] == 1
    assert s["avg_context_reuse_rate"] == 0.65
    assert s["record_count"] == 2


def test_meter_missing_fields_explicit_none():
    m = TokenMeter()
    m.add(UsageRecord(run_id="r1", agent_id="a1", model="x", provider="p"))  # no tokens
    s = m.summary()
    assert s["total_input_tokens"] is None
    assert s["total_tokens"] is None
    assert s["total_cost_usd"] is None
