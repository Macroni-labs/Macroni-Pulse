"""Tests for the Meko integration package.

Covers the mock adapter end-to-end and the factory's selection logic,
including programmed failures (auth / timeout / connection) and graceful
degradation. No live Meko is required.
"""

from __future__ import annotations

import asyncio
import os

import pytest

# Ensure a mock (offline) environment regardless of the user's shell.
os.environ.setdefault("MEKO_ENABLED", "false")

from meko.adapter import MekoAdapter, map_meko_error  # noqa: E402
from meko.errors import (  # noqa: E402
    MekoAuthenticationError,
    MekoConnectionError,
    MekoError,
    MekoNotConfiguredError,
    MekoOperationError,
    MekoTimeoutError,
    MekoUnavailableError,
)
from meko.factory import build_adapter, build_mock_adapter  # noqa: E402
from meko.mock_adapter import MockMekoAdapter  # noqa: E402
from meko.mcp_adapter import McpMekoAdapter  # noqa: E402
from meko.types import (  # noqa: E402
    MekoDocument,
    MekoHealth,
    MekoMemory,
    MekoSearchResult,
    MekoTokenUsage,
)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# --------------------------------------------------------------------------- #
# mock adapter
# --------------------------------------------------------------------------- #
def test_mock_validate_connection_success():
    adapter = build_mock_adapter()
    health = _run(adapter.validate_connection())
    assert isinstance(health, MekoHealth)
    assert health.reachable is True
    assert health.authenticated is True
    assert health.datapack_id == "macroni-pulse-demo"


def test_mock_connection_failure_degrades_gracefully():
    adapter = build_mock_adapter()
    adapter.set_connection_failure(MekoConnectionError("refused"))
    health = _run(adapter.validate_connection())
    assert health.reachable is False
    assert "refused" in (health.error or "")


def test_mock_ensure_ready_raises_when_unreachable():
    adapter = build_mock_adapter()
    adapter.set_connection_failure()
    with pytest.raises(MekoConnectionError):
        _run(adapter.ensure_ready())


def test_mock_add_and_retrieve_knowledge():
    adapter = build_mock_adapter()
    mem_id = _run(
        adapter.add_knowledge("use FastAPI Depends for auth", source="reviewer", tags=["auth"], verified=True)
    )
    assert isinstance(mem_id, str) and mem_id
    results = _run(adapter.retrieve_memories(top_k=5))
    assert any(m.id == mem_id for m in results)
    assert results[0].source == "reviewer"


def test_mock_search_context_returns_relevant_memories():
    adapter = build_mock_adapter()
    _run(adapter.add_knowledge("pagination uses cursor-based tokens", source="architect", tags=["pagination"]))
    _run(adapter.add_knowledge("auth uses JWT bearer tokens", source="architect", tags=["auth"]))
    results = _run(adapter.search_context("pagination", top_k=5))
    assert isinstance(results, MekoSearchResult)
    assert len(results.memories) == 1
    assert "pagination" in results.memories[0].content


def test_mock_share_and_record_conversation():
    adapter = build_mock_adapter()
    share_id = _run(adapter.share_knowledge("remember the datapack", source="agent-1"))
    assert isinstance(share_id, str) and share_id
    conv_id = _run(
        adapter.record_conversation(run_id="run-1", agent_id="agent-1", messages=[{"role": "user", "content": "hi"}])
    )
    assert conv_id == "run-1"


def test_mock_record_token_usage():
    adapter = build_mock_adapter()
    usage = MekoTokenUsage(
        run_id="run-1",
        agent_id="agent-1",
        input_tokens=100,
        output_tokens=50,
        cached_input_tokens=20,
        total_tokens=150,
        api_cost=0.003,
    )
    record_id = _run(adapter.record_token_usage(usage))
    assert record_id == "run-1"
    assert len(adapter.token_usages) == 1
    assert adapter.token_usages[0].total_tokens == 150


def test_mock_programmed_failures_are_not_silent():
    adapter = build_mock_adapter()
    adapter.program_failure("add_knowledge", MekoAuthenticationError("bad key"), times=1)
    with pytest.raises(MekoAuthenticationError):
        _run(adapter.add_knowledge("x", source="s"))
    # After the programmed failure count is exhausted, it succeeds again.
    mem_id = _run(adapter.add_knowledge("x", source="s"))
    assert isinstance(mem_id, str)


def test_mock_is_mock_flag():
    assert build_mock_adapter().is_mock is True


# --------------------------------------------------------------------------- #
# error mapping
# --------------------------------------------------------------------------- #
def test_map_meko_error_auth():
    err = map_meko_error(Exception("401 Unauthorized: invalid key"))
    assert isinstance(err, MekoAuthenticationError)


def test_map_meko_error_timeout():
    err = map_meko_error(Exception("request timed out"))
    assert isinstance(err, MekoTimeoutError)


def test_map_meko_error_connection():
    err = map_meko_error(Exception("connection refused"))
    assert isinstance(err, MekoConnectionError)


def test_map_meko_error_generic():
    err = map_meko_error(Exception("something broke"))
    assert isinstance(err, MekoOperationError)


def test_map_meko_error_passes_through_meko_errors():
    inner = MekoTimeoutError("boom")
    assert map_meko_error(inner) is inner


# --------------------------------------------------------------------------- #
# factory selection logic
# --------------------------------------------------------------------------- #
def test_factory_defaults_to_mock(monkeypatch):
    monkeypatch.delenv("MEKO_ENABLED", raising=False)
    monkeypatch.delenv("MEKO_URL", raising=False)
    monkeypatch.delenv("MEKO_COMMAND", raising=False)
    adapter = build_adapter()
    assert isinstance(adapter, MockMekoAdapter)
    assert adapter.is_mock is True


def test_factory_raises_when_live_requested_but_unconfigured(monkeypatch):
    monkeypatch.setenv("MEKO_ENABLED", "true")
    monkeypatch.delenv("MEKO_URL", raising=False)
    monkeypatch.delenv("MEKO_COMMAND", raising=False)
    with pytest.raises(MekoNotConfiguredError):
        build_adapter()


def test_factory_raises_when_live_requested_without_key(monkeypatch):
    monkeypatch.setenv("MEKO_ENABLED", "true")
    monkeypatch.setenv("MEKO_URL", "http://meko.example/mcp")
    monkeypatch.delenv("MEKO_API_KEY", raising=False)
    with pytest.raises(MekoNotConfiguredError):
        build_adapter()


def test_factory_builds_mcp_adapter_when_fully_configured(monkeypatch):
    monkeypatch.setenv("MEKO_ENABLED", "true")
    monkeypatch.setenv("MEKO_URL", "http://meko.example/mcp")
    monkeypatch.setenv("MEKO_API_KEY", "secret")
    monkeypatch.delenv("MEKO_COMMAND", raising=False)
    adapter = build_adapter(datapack_id="dp-1")
    assert isinstance(adapter, McpMekoAdapter)  # noqa: F821 (imported via package)
    assert adapter.is_mock is False
    assert adapter.datapack_id == "dp-1"


def test_meko_unavailable_error_exists():
    assert issubclass(MekoUnavailableError, MekoError)
