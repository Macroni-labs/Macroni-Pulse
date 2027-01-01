"""Meko integration: abstract port interface.

This is the contract every Meko adapter must satisfy. The concrete
implementations are:

- ``McpMekoAdapter``  — real Meko MCP server (wired to the user's Meko
  credentials/datapack; exact tool names must be verified against
  https://docs.mekodata.ai because Meko's schema is not indexed in any
  documentation source available to this build).
- ``MockMekoAdapter`` — fully programmable in-memory adapter used for
  offline tests and as the fallback when Meko is unreachable.

Important: a run executed through the mock adapter (or any fallback) is
marked ``meko_available=False`` and is **never** reported as a successful
Meko-enabled experiment.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

from .errors import (
    MekoAuthenticationError,
    MekoConnectionError,
    MekoError,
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

logger = logging.getLogger("macroni.meko")


class MekoAdapter(ABC):
    """Abstract Meko port.

    Subclasses implement the real protocol. All methods are async so a
    real network-backed adapter never blocks the API event loop.
    """

    def __init__(self, datapack_id: str = "macroni-pulse-demo") -> None:
        self.datapack_id = datapack_id

    # ---------------------------------------------------------------- lifecycle

    @abstractmethod
    async def validate_connection(self) -> MekoHealth:
        """Check Meko is reachable, authenticated, and the datapack exists.

        Returns a :class:`MekoHealth` record. Never raises for a routine
        "unavailable" result — callers decide whether to degrade or fail.
        """

    @abstractmethod
    async def ensure_ready(self) -> None:
        """Raise if Meko cannot be used at all.

        - Raises :class:`MekoNotConfiguredError` when no credentials are set.
        - Raises :class:`MekoAuthenticationError` on bad credentials.
        - Raises :class:`MekoConnectionError` when the service is unreachable.
        """

    # ------------------------------------------------------------ context search

    @abstractmethod
    async def search_context(
        self,
        query: str,
        *,
        task_category: str | None = None,
        top_k: int = 10,
    ) -> MekoSearchResult:
        """Search project context relevant to ``query``.

        Considers semantic relevance, file/path relevance, task category,
        project architecture, previously verified decisions, current task
        dependencies, and knowledge freshness.
        """

    @abstractmethod
    async def retrieve_memories(
        self,
        *,
        agent_id: str | None = None,
        task_id: str | None = None,
        top_k: int = 10,
    ) -> list[MekoMemory]:
        """Retrieve relevant memories for an agent / task."""

    @abstractmethod
    async def add_knowledge(
        self,
        content: str,
        *,
        source: str,
        tags: list[str] | None = None,
        verified: bool = True,
    ) -> str:
        """Add verified knowledge to the shared datapack. Returns the memory id."""

    @abstractmethod
    async def retrieve_documentation(
        self,
        *,
        topic: str | None = None,
        top_k: int = 10,
    ) -> list[MekoDocument]:
        """Retrieve project documentation relevant to ``topic``."""

    @abstractmethod
    async def share_knowledge(
        self,
        content: str,
        *,
        source: str,
        target_sessions: list[str] | None = None,
    ) -> str:
        """Share knowledge across agent sessions. Returns the share id."""

    # ------------------------------------------------------- conversation / trace

    @abstractmethod
    async def record_conversation(
        self,
        *,
        run_id: str,
        agent_id: str,
        messages: list[dict[str, Any]],
    ) -> str:
        """Record a conversation/artifact where supported. Returns the record id."""

    @abstractmethod
    async def retrieve_decision_traces(
        self,
        *,
        run_id: str | None = None,
        agent_id: str | None = None,
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        """Retrieve decision traces where supported."""

    # --------------------------------------------------------------- token usage

    @abstractmethod
    async def record_token_usage(self, usage: MekoTokenUsage) -> str:
        """Record token usage using Meko's supported mechanism. Returns the record id."""

    # ---------------------------------------------------------------- helpers

    @property
    @abstractmethod
    def is_mock(self) -> bool:
        """True for the offline mock adapter."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable adapter name for logs."""


def map_meko_error(exc: Exception) -> MekoError:
    """Normalise provider/transport errors into :class:`MekoError` subclasses.

    Used by concrete adapters so callers can handle a single, documented
    error hierarchy regardless of the underlying transport.
    """
    if isinstance(exc, MekoError):
        return exc
    msg = str(exc)
    lower = msg.lower()
    if any(k in lower for k in ("unauthorized", "401", "403", "forbidden", "invalid key", "credentials")):
        return MekoAuthenticationError(msg)
    if any(k in lower for k in ("timeout", "timed out", "deadline")):
        return MekoTimeoutError(msg)
    if any(k in lower for k in ("connection refused", "unreachable", "network", "dns", "connect")):
        return MekoConnectionError(msg)
    return MekoOperationError(msg)
