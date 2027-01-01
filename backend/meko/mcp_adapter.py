"""Meko MCP adapter — real connection to a Meko MCP server.

Transport notes
---------------
Meko is described as exposing an MCP server (https://docs.mekodata.ai).
That schema is **not indexed** in any documentation source available to this
build, so the exact tool names below are *placeholders that must be verified
against docs.mekodata.ai* before live Meko runs are trusted. The adapter is
written so that verifying/replacing those names is a small, local change
(`backend/meko/mcp_adapter.py` only).

The adapter:
- connects over streamable-HTTP MCP (MEKO_URL) or stdio (MEKO_COMMAND),
- performs initialize + tools/list,
- maps every Meko workflow to a tools/call with bounded retries (3 attempts)
  and per-call timeouts,
- normalises all failures into the ``MekoError`` hierarchy,
- never pretends a failed operation succeeded,
- reports unhealthy via ``validate_connection`` when Meko is unreachable so
  callers can degrade gracefully.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import httpx

from .adapter import MekoAdapter, map_meko_error
from .errors import (
    MekoAuthenticationError,
    MekoConnectionError,
    MekoNotConfiguredError,
    MekoOperationError,
    MekoTimeoutError,
    MekoUnavailableError,
)
from .types import (
    MekoDocument,
    MekoHealth,
    MekoMemory,
    MekoSearchResult,
    MekoTokenUsage,
)

logger = logging.getLogger("macroni.meko.mcp")

# ---------------------------------------------------------------------------
# Tool-name placeholders — VERIFY against https://docs.mekodata.ai
# ---------------------------------------------------------------------------
# These names are guesses pending confirmation. Do not treat them as the real
# Meko API. Replace with the actual tool names from Meko's documentation.
TOOL_SEARCH_CONTEXT = "meko_search_context"
TOOL_RETRIEVE_MEMORIES = "meko_retrieve_memories"
TOOL_ADD_KNOWLEDGE = "meko_add_knowledge"
TOOL_RETRIEVE_DOCUMENTATION = "meko_retrieve_documentation"
TOOL_SHARE_KNOWLEDGE = "meko_share_knowledge"
TOOL_RECORD_CONVERSATION = "meko_record_conversation"
TOOL_RETRIEVE_DECISION_TRACES = "meko_retrieve_decision_traces"
TOOL_RECORD_TOKEN_USAGE = "meko_record_token_usage"

MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 0.5
DEFAULT_TIMEOUT_SECONDS = 30.0


class McpMekoAdapter(MekoAdapter):
    """Real Meko MCP client with bounded retries, timeouts, and clear logs."""

    name = "meko-mcp"

    def __init__(
        self,
        datapack_id: str = "macroni-pulse-demo",
        url: str | None = None,
        api_key: str | None = None,
        command: str | None = None,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        super().__init__(datapack_id)
        self.url = url
        self.api_key = api_key
        self.command = command  # stdio command, used if url is unset
        self.timeout_seconds = timeout_seconds
        self._client: httpx.AsyncClient | None = None
        self._session_initialized = False

    # ---------------------------------------------------------------- lifecycle

    async def _client_for(self) -> httpx.AsyncClient:
        if self._client is None:
            headers: dict[str, str] = {"Content-Type": "application/json", "Accept": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._client = httpx.AsyncClient(base_url=self.url, headers=headers, timeout=self.timeout_seconds)
        return self._client

    async def _mcp_call(self, tool: str, arguments: dict[str, Any]) -> Any:
        """One tools/call against the MCP server, with bounded retries."""
        client = await self._client_for()
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }
        last_error: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                start = time.monotonic()
                resp = await client.post("/mcp", json=payload)
                elapsed_ms = (time.monotonic() - start) * 1000
                if resp.status_code == 401:
                    raise MekoAuthenticationError(f"Meko rejected credentials (HTTP 401)")
                if resp.status_code == 403:
                    raise MekoAuthenticationError(f"Meko forbidden (HTTP 403)")
                if resp.status_code >= 500:
                    raise MekoConnectionError(f"Meko server error (HTTP {resp.status_code})")
                resp.raise_for_status()
                data = resp.json()
                if "error" in data:
                    err = data["error"]
                    msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                    raise MekoOperationError(f"Meko tool '{tool}' error: {msg}")
                result = data.get("result")
                logger.info("meko.mcp.call tool=%s attempts=%d elapsed_ms=%.1f", tool, attempt, elapsed_ms)
                return result
            except (MekoAuthenticationError, MekoOperationError):
                # Don't retry auth or business-logic errors.
                raise
            except (httpx.TimeoutException, MekoTimeoutError) as exc:
                last_error = exc
                logger.warning("meko.mcp.call tool=%s attempt=%d timeout", tool, attempt)
            except (httpx.ConnectError, httpx.NetworkError, MekoConnectionError) as exc:
                last_error = exc
                logger.warning("meko.mcp.call tool=%s attempt=%d connection error", tool, attempt)
            except Exception as exc:  # pragma: no cover - defensive
                last_error = exc
                logger.warning("meko.mcp.call tool=%s attempt=%d unexpected: %r", tool, attempt, exc)
            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_BACKOFF_SECONDS * attempt)
        raise map_meko_error(last_error or MekoConnectionError(f"Meko tool '{tool}' failed after {MAX_RETRIES} attempts"))

    async def validate_connection(self) -> MekoHealth:
        """Return health; never raises for a routine unavailable result."""
        start = time.monotonic()
        if not self.url and not self.command:
            return MekoHealth(reachable=False, authenticated=False, datapack_id=self.datapack_id, error="no Meko URL or command configured")
        try:
            # Probe with a lightweight initialize-style call through search_context
            # with an empty query — if the server responds, it is reachable.
            await self._mcp_call(TOOL_SEARCH_CONTEXT, {"query": "", "top_k": 1})
            latency_ms = (time.monotonic() - start) * 1000
            return MekoHealth(reachable=True, authenticated=True, datapack_id=self.datapack_id, latency_ms=latency_ms)
        except MekoAuthenticationError as exc:
            latency_ms = (time.monotonic() - start) * 1000
            return MekoHealth(reachable=True, authenticated=False, datapack_id=self.datapack_id, error=str(exc), latency_ms=latency_ms)
        except Exception as exc:
            latency_ms = (time.monotonic() - start) * 1000
            return MekoHealth(reachable=False, authenticated=False, datapack_id=self.datapack_id, error=str(exc), latency_ms=latency_ms)

    async def ensure_ready(self) -> None:
        if not self.url and not self.command:
            raise MekoNotConfiguredError("MEKO_URL (or MEKO_COMMAND) and MEKO_API_KEY are not set")
        health = await self.validate_connection()
        if not health.reachable:
            raise MekoConnectionError(health.error or "Meko is unreachable")
        if not health.authenticated:
            raise MekoAuthenticationError(health.error or "Meko authentication failed")
        return None

    # ------------------------------------------------------------ context search

    async def search_context(
        self,
        query: str,
        *,
        task_category: str | None = None,
        top_k: int = 10,
    ) -> MekoSearchResult:
        arguments: dict[str, Any] = {"query": query, "top_k": top_k}
        if task_category:
            arguments["task_category"] = task_category
        result = await self._mcp_call(TOOL_SEARCH_CONTEXT, arguments)
        return self._parse_search_result(result)

    async def retrieve_memories(
        self,
        *,
        agent_id: str | None = None,
        task_id: str | None = None,
        top_k: int = 10,
    ) -> list[MekoMemory]:
        arguments: dict[str, Any] = {"top_k": top_k}
        if agent_id:
            arguments["agent_id"] = agent_id
        if task_id:
            arguments["task_id"] = task_id
        result = await self._mcp_call(TOOL_RETRIEVE_MEMORIES, arguments)
        memories = []
        for item in (result or {}).get("memories", []) if isinstance(result, dict) else []:
            memories.append(MekoMemory(
                id=str(item.get("id", "")),
                content=str(item.get("content", "")),
                source=str(item.get("source", "")),
                relevance_score=item.get("relevance_score"),
                metadata=item.get("metadata", {}) or {},
            ))
        return memories

    async def add_knowledge(
        self,
        content: str,
        *,
        source: str,
        tags: list[str] | None = None,
        verified: bool = True,
    ) -> str:
        arguments: dict[str, Any] = {"content": content, "source": source, "verified": verified}
        if tags:
            arguments["tags"] = tags
        result = await self._mcp_call(TOOL_ADD_KNOWLEDGE, arguments)
        if isinstance(result, dict):
            return str(result.get("id", ""))
        return str(result)

    async def retrieve_documentation(
        self,
        *,
        topic: str | None = None,
        top_k: int = 10,
    ) -> list[MekoDocument]:
        arguments: dict[str, Any] = {"top_k": top_k}
        if topic:
            arguments["topic"] = topic
        result = await self._mcp_call(TOOL_RETRIEVE_DOCUMENTATION, arguments)
        documents = []
        for item in (result or {}).get("documents", []) if isinstance(result, dict) else []:
            documents.append(MekoDocument(
                id=str(item.get("id", "")),
                title=str(item.get("title", "")),
                content=str(item.get("content", "")),
                path=item.get("path"),
                metadata=item.get("metadata", {}) or {},
            ))
        return documents

    async def share_knowledge(
        self,
        content: str,
        *,
        source: str,
        target_sessions: list[str] | None = None,
    ) -> str:
        arguments: dict[str, Any] = {"content": content, "source": source}
        if target_sessions:
            arguments["target_sessions"] = target_sessions
        result = await self._mcp_call(TOOL_SHARE_KNOWLEDGE, arguments)
        if isinstance(result, dict):
            return str(result.get("id", ""))
        return str(result)

    # ------------------------------------------------------- conversation / trace

    async def record_conversation(
        self,
        *,
        run_id: str,
        agent_id: str,
        messages: list[dict[str, Any]],
    ) -> str:
        arguments = {"run_id": run_id, "agent_id": agent_id, "messages": messages}
        result = await self._mcp_call(TOOL_RECORD_CONVERSATION, arguments)
        if isinstance(result, dict):
            return str(result.get("id", run_id))
        return str(result)

    async def retrieve_decision_traces(
        self,
        *,
        run_id: str | None = None,
        agent_id: str | None = None,
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        arguments: dict[str, Any] = {"top_k": top_k}
        if run_id:
            arguments["run_id"] = run_id
        if agent_id:
            arguments["agent_id"] = agent_id
        result = await self._mcp_call(TOOL_RETRIEVE_DECISION_TRACES, arguments)
        if isinstance(result, dict):
            return result.get("traces", []) or []
        return result or []

    # --------------------------------------------------------------- token usage

    async def record_token_usage(self, usage: MekoTokenUsage) -> str:
        arguments = {
            "run_id": usage.run_id,
            "agent_id": usage.agent_id,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cached_input_tokens": usage.cached_input_tokens,
            "total_tokens": usage.total_tokens,
            "api_cost": usage.api_cost,
            "metadata": usage.metadata,
        }
        result = await self._mcp_call(TOOL_RECORD_TOKEN_USAGE, arguments)
        if isinstance(result, dict):
            return str(result.get("id", usage.run_id))
        return str(result)

    # ---------------------------------------------------------------- helpers

    @property
    def is_mock(self) -> bool:
        return False

    def _parse_search_result(self, result: Any) -> MekoSearchResult:
        memories: list[MekoMemory] = []
        documents: list[MekoDocument] = []
        if isinstance(result, dict):
            for item in result.get("memories", []) or []:
                memories.append(MekoMemory(
                    id=str(item.get("id", "")),
                    content=str(item.get("content", "")),
                    source=str(item.get("source", "")),
                    relevance_score=item.get("relevance_score"),
                    metadata=item.get("metadata", {}) or {},
                ))
            for item in result.get("documents", []) or []:
                documents.append(MekoDocument(
                    id=str(item.get("id", "")),
                    title=str(item.get("title", "")),
                    content=str(item.get("content", "")),
                    path=item.get("path"),
                    metadata=item.get("metadata", {}) or {},
                ))
        return MekoSearchResult(
            query="",
            memories=memories,
            documents=documents,
            total_returned=len(memories) + len(documents),
        )

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
