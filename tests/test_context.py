"""Tests for context optimization pipeline and optimization modes.

Offline: no Meko, no network, no API keys.
"""

from __future__ import annotations

import pytest

from context.pipeline import (
    ContextPackage,
    RetrievedItem,
    analyze_project,
    classify_task,
    deduplicate,
    estimate_tokens,
    fallback_context,
    filter_by_relevance,
    summarize_context,
    validate_token_budget,
)
from optimization.modes import (
    OptimizationMode,
    config_for_mode,
    is_valid_mode,
)


# --------------------------------------------------------------------------- #
# estimate_tokens
# --------------------------------------------------------------------------- #
def test_estimate_tokens():
    assert estimate_tokens("") == 1
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("a" * 400) == 100


# --------------------------------------------------------------------------- #
# classify_task
# --------------------------------------------------------------------------- #
def test_classify_task_validation():
    assert classify_task("Add input validation to the function") == "validation"


def test_classify_task_bugfix():
    assert classify_task("Fix the off-by-one bug in pagination") == "bugfix"


def test_classify_task_auth():
    assert classify_task("Add an authentication feature with API key") == "auth"


def test_classify_task_general():
    assert classify_task("Do something unrelated") == "general"


def test_classify_task_empty():
    assert classify_task("") == "general"


# --------------------------------------------------------------------------- #
# filter_by_relevance
# --------------------------------------------------------------------------- #
def _item(iid, content, source="s", path=None, score=None):
    return RetrievedItem(
        id=iid, content=content, source=source, kind="memory",
        relevance_score=score, path=path,
    )


def test_filter_by_relevance_ranks_task_keywords():
    items = [
        _item("a", "pagination cursor limit next_cursor", source="arch"),
        _item("b", "unrelated poetry about trees", source="arch"),
        _item("c", "pagination helps large lists", source="arch"),
    ]
    out = filter_by_relevance(items, "add cursor pagination", "pagination")
    assert len(out) == 2
    assert out[0].id == "a"  # most keyword overlap
    assert out[1].id == "c"


def test_filter_by_relevance_path_relevance():
    items = [
        _item("a", "content", path="src/pagination.py"),
        _item("b", "content", path="src/poetry.py"),
    ]
    out = filter_by_relevance(items, "pagination", "pagination")
    assert out[0].id == "a"


def test_filter_by_relevance_empty():
    assert filter_by_relevance([], "x", "x") == []


# --------------------------------------------------------------------------- #
# deduplicate
# --------------------------------------------------------------------------- #
def test_deduplicate_removes_exact_duplicates():
    items = [
        _item("a", "same content", source="s1"),
        _item("b", "same content", source="s2"),
        _item("c", "different content", source="s3"),
    ]
    kept, removed = deduplicate(items)
    assert len(kept) == 2
    assert len(removed) == 1
    assert removed[0].id == "b"
    # Source reference preserved on kept item.
    assert "s2" in str(kept[0].metadata.get("duplicate_sources", []))


def test_deduplicate_no_duplicates():
    items = [_item("a", "one"), _item("b", "two")]
    kept, removed = deduplicate(items)
    assert len(kept) == 2
    assert removed == []


# --------------------------------------------------------------------------- #
# summarize_context
# --------------------------------------------------------------------------- #
def test_summarize_context_preserves_items():
    items = [_item("a", "requirement: use HTTPS", source="s1"), _item("b", "constraint: no eval", source="s2")]
    summary = summarize_context(items, "secure the app")
    assert "secure the app" in summary
    assert "use HTTPS" in summary
    assert "no eval" in summary


# --------------------------------------------------------------------------- #
# validate_token_budget
# --------------------------------------------------------------------------- #
def test_validate_token_budget_within_limit():
    items = [_item("a", "short")]
    out, total, limitation = validate_token_budget(items, budget=1000)
    assert limitation is None
    assert out == items


def test_validate_token_budget_exceeded_prioritizes_correctness():
    items = [_item("a", "x" * 10000)]
    out, total, limitation = validate_token_budget(items, budget=10)
    assert limitation is not None
    assert "exceed budget" in limitation
    # Items NOT truncated (correctness prioritized).
    assert out == items


def test_validate_token_budget_none():
    items = [_item("a", "short")]
    out, total, limitation = validate_token_budget(items, budget=None)
    assert limitation is None
    assert out == items


# --------------------------------------------------------------------------- #
# fallback_context
# --------------------------------------------------------------------------- #
def test_fallback_context_marks_meko_unavailable():
    fb = fallback_context("do x", "general", "meko down")
    assert fb.meko_available is False
    assert fb.meko_unavailable_reason == "meko down"
    assert len(fb.selected_items) == 1
    assert fb.selected_items[0].content == "do x"


# --------------------------------------------------------------------------- #
# analyze_project (stdlib-only, safe on any snapshot)
# --------------------------------------------------------------------------- #
def test_analyze_project_on_self(tmp_path):
    # Analyze the backend folder itself (small, safe).
    snap = analyze_project("backend")
    assert snap.file_count >= 1
    assert snap.language == "Python"
    assert snap.root


# --------------------------------------------------------------------------- #
# optimization modes
# --------------------------------------------------------------------------- #
def test_config_for_mode_full():
    c = config_for_mode("full")
    assert c.mode == "full"
    assert c.reuse_existing_code is True
    assert c.add_tests is True
    assert c.check_security is True


def test_config_for_mode_lite():
    c = config_for_mode("lite")
    assert c.add_tests is False
    assert c.concise_report is True


def test_config_for_mode_ultra():
    c = config_for_mode("ultra")
    assert c.question_requirements is True
    assert c.detailed_review is True


def test_config_for_mode_off():
    c = config_for_mode("off")
    assert c.check_security is False
    assert c.reuse_existing_code is False


def test_config_for_mode_unknown_defaults_full():
    c = config_for_mode("nope")
    assert c.mode == "full"


def test_is_valid_mode():
    assert is_valid_mode("lite")
    assert is_valid_mode("full")
    assert is_valid_mode("ultra")
    assert is_valid_mode("off")
    assert is_valid_mode("nonsense") is False
