"""Meko integration: typed models for the context/memory layer."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class MekoMemory:
    """A single memory retrieved from / stored in Meko."""

    id: str
    content: str
    source: str
    relevance_score: float | None = None
    retrieved_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MekoDocument:
    """A project document retrieved from Meko."""

    id: str
    title: str
    content: str
    path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MekoSearchResult:
    """Result of a Meko context search."""

    query: str
    memories: list[MekoMemory] = field(default_factory=list)
    documents: list[MekoDocument] = field(default_factory=list)
    total_returned: int = 0


@dataclass
class MekoTokenUsage:
    """Token usage recorded against Meko."""

    run_id: str
    agent_id: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    total_tokens: int | None = None
    api_cost: float | None = None
    recorded_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MekoHealth:
    """Meko connection health."""

    reachable: bool
    authenticated: bool
    datapack_id: str | None = None
    error: str | None = None
    latency_ms: float | None = None
