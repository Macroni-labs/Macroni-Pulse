"""Meko mock adapter — offline / test implementation.

Programmable in-memory adapter. Never pretends an operation succeeded when it
did not: every method returns a success flag and an error when programmed to
fail, and callers can inspect ``calls`` to assert what was attempted.

A run executed through this adapter has ``meko_available=False``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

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


@dataclass
class _ProgrammedFailure:
    method: str
    error: Exception
    times: int = 1  # how many times to fail before succeeding
    count: int = 0


@dataclass
class _RecordedCall:
    method: str
    args: tuple
    kwargs: dict


class MockMekoAdapter(MekoAdapter):
    """In-memory Meko stand-in for offline tests and graceful fallback."""

    name = "meko-mock"

    def __init__(self, datapack_id: str = "macroni-pulse-demo") -> None:
        super().__init__(datapack_id)
        self.calls: list[_RecordedCall] = []
        self.failures: list[_ProgrammedFailure] = []
        self._should_fail_connect = False
        self._connect_error: Exception | None = None

        # In-memory stores
        self.memories: dict[str, MekoMemory] = {}
        self.documents: dict[str, MekoDocument] = {}
        self.token_usages: list[MekoTokenUsage] = []
        self.conversations: dict[str, list[dict[str, Any]]] = {}
        self.decision_traces: list[dict[str, Any]] = []
        self.shared_knowledge: list[dict[str, Any]] = []

    # ---------------------------------------------------------------- lifecycle

    async def validate_connection(self) -> MekoHealth:
        self.calls.append(_RecordedCall("validate_connection", (), {}))
        self._maybe_fail("validate_connection")
        if self._should_fail_connect:
            return MekoHealth(
                reachable=False,
                authenticated=False,
                datapack_id=self.datapack_id,
                error=str(self._connect_error or MekoConnectionError("mock connection failed")),
            )
        return MekoHealth(
            reachable=True,
            authenticated=True,
            datapack_id=self.datapack_id,
            latency_ms=1.0,
        )

    async def ensure_ready(self) -> None:
        self.calls.append(_RecordedCall("ensure_ready", (), {}))
        self._maybe_fail("ensure_ready")
        if self._should_fail_connect:
            raise map_meko_error(self._connect_error or MekoConnectionError("mock not configured"))
        # Mock is always "configured"
        return None

    # ------------------------------------------------------------ context search

    async def search_context(
        self,
        query: str,
        *,
        task_category: str | None = None,
        top_k: int = 10,
    ) -> MekoSearchResult:
        self.calls.append(
            _RecordedCall(
                "search_context",
                (query,),
                {"task_category": task_category, "top_k": top_k},
            )
        )
        self._maybe_fail("search_context")
        matches = [
            m
            for m in self.memories.values()
            if query.lower() in m.content.lower()
            or query.lower() in m.source.lower()
        ]
        matches.sort(key=lambda m: (m.relevance_score or 0), reverse=True)
        selected = matches[:top_k]
        return MekoSearchResult(
            query=query,
            memories=selected,
            documents=[],
            total_returned=len(selected),
        )

    async def retrieve_memories(
        self,
        *,
        agent_id: str | None = None,
        task_id: str | None = None,
        top_k: int = 10,
    ) -> list[MekoMemory]:
        self.calls.append(
            _RecordedCall(
                "retrieve_memories",
                (),
                {"agent_id": agent_id, "task_id": task_id, "top_k": top_k},
            )
        )
        self._maybe_fail("retrieve_memories")
        results = list(self.memories.values())
        if agent_id:
            results = [m for m in results if m.metadata.get("agent_id") == agent_id]
        if task_id:
            results = [m for m in results if m.metadata.get("task_id") == task_id]
        return results[:top_k]

    async def add_knowledge(
        self,
        content: str,
        *,
        source: str,
        tags: list[str] | None = None,
        verified: bool = True,
    ) -> str:
        self.calls.append(
            _RecordedCall(
                "add_knowledge",
                (content,),
                {"source": source, "tags": tags, "verified": verified},
            )
        )
        self._maybe_fail("add_knowledge")
        import uuid

        mem_id = str(uuid.uuid4())
        self.memories[mem_id] = MekoMemory(
            id=mem_id,
            content=content,
            source=source,
            metadata={"tags": tags or [], "verified": verified},
        )
        return mem_id

    async def retrieve_documentation(
        self,
        *,
        topic: str | None = None,
        top_k: int = 10,
    ) -> list[MekoDocument]:
        self.calls.append(
            _RecordedCall("retrieve_documentation", (), {"topic": topic, "top_k": top_k})
        )
        self._maybe_fail("retrieve_documentation")
        results = list(self.documents.values())
        if topic:
            results = [d for d in results if topic.lower() in d.title.lower() or topic.lower() in d.content.lower()]
        return results[:top_k]

    async def share_knowledge(
        self,
        content: str,
        *,
        source: str,
        target_sessions: list[str] | None = None,
    ) -> str:
        self.calls.append(
            _RecordedCall(
                "share_knowledge",
                (content,),
                {"source": source, "target_sessions": target_sessions},
            )
        )
        self._maybe_fail("share_knowledge")
        import uuid

        share_id = str(uuid.uuid4())
        self.shared_knowledge.append(
            {"id": share_id, "content": content, "source": source, "target_sessions": target_sessions or []}
        )
        return share_id

    # ------------------------------------------------------- conversation / trace

    async def record_conversation(
        self,
        *,
        run_id: str,
        agent_id: str,
        messages: list[dict[str, Any]],
    ) -> str:
        self.calls.append(
            _RecordedCall(
                "record_conversation",
                (),
                {"run_id": run_id, "agent_id": agent_id, "messages": messages},
            )
        )
        self._maybe_fail("record_conversation")
        self.conversations[run_id] = list(messages)
        return run_id

    async def retrieve_decision_traces(
        self,
        *,
        run_id: str | None = None,
        agent_id: str | None = None,
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        self.calls.append(
            _RecordedCall(
                "retrieve_decision_traces",
                (),
                {"run_id": run_id, "agent_id": agent_id, "top_k": top_k},
            )
        )
        self._maybe_fail("retrieve_decision_traces")
        results = list(self.decision_traces)
        if run_id:
            results = [t for t in results if t.get("run_id") == run_id]
        if agent_id:
            results = [t for t in results if t.get("agent_id") == agent_id]
        return results[:top_k]

    # --------------------------------------------------------------- token usage

    async def record_token_usage(self, usage: MekoTokenUsage) -> str:
        self.calls.append(
            _RecordedCall("record_token_usage", (usage,), {})
        )
        self._maybe_fail("record_token_usage")
        self.token_usages.append(usage)
        return usage.run_id

    # ---------------------------------------------------------------- helpers

    @property
    def is_mock(self) -> bool:
        return True

    # ---------------------------------------------------------------- test knobs

    def program_failure(self, method: str, error: Exception, times: int = 1) -> None:
        """Program ``method`` to raise ``error`` ``times`` times, then succeed."""
        self.failures.append(_ProgrammedFailure(method=method, error=error, times=times))

    def set_connection_failure(self, error: Exception | None = None) -> None:
        """Make connection validation fail with ``error`` (default connection error)."""
        self._should_fail_connect = True
        self._connect_error = error or MekoConnectionError("mock connection refused")

    def clear(self) -> None:
        """Reset all in-memory state and call history."""
        self.calls.clear()
        self.failures.clear()
        self.memories.clear()
        self.documents.clear()
        self.token_usages.clear()
        self.conversations.clear()
        self.decision_traces.clear()
        self.shared_knowledge.clear()
        self._should_fail_connect = False
        self._connect_error = None

    # ---------------------------------------------------------------- internals

    def _maybe_fail(self, method: str) -> None:
        for failure in self.failures:
            if failure.method != method:
                continue
            failure.count += 1
            if failure.count <= failure.times:
                raise failure.error
        # If a failure was programmed with times=0 it never triggers; clean it up.
        self.failures = [f for f in self.failures if not (f.method == method and f.count >= f.times)]
