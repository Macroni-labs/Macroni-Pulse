"""Agent base class — shared identity, session tracking, and usage accounting.

Every agent is independently identifiable: it has its own run ID, agent id,
identity (role), task, conversation/session tracking and a measurable usage
record produced by the token meter.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from accounting.token_meter import TokenMeter
from accounting.usage_record import UsageRecord


@dataclass
class AgentIdentity:
    agent_id: str
    role: str  # "researcher" | "implementer" | "reviewer"
    name: str
    provider: str
    model: str


@dataclass
class AgentResult:
    """Outcome of an agent executing a task."""

    agent_id: str
    role: str
    task_id: str
    status: str  # "completed" | "failed" | "cancelled"
    output: str = ""
    summary: str = ""
    usage: UsageRecord | None = None
    error: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_s: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseAgent:
    """Base agent with identity, session tracking, and usage accounting."""

    def __init__(
        self,
        *,
        role: str,
        name: str,
        provider: str,
        model: str,
        agent_id: str | None = None,
        meter: TokenMeter | None = None,
    ) -> None:
        self.agent_id = agent_id or str(uuid.uuid4())
        self.role = role
        self.name = name
        self.provider = provider
        self.model = model
        self.meter = meter or TokenMeter()
        self.session_id = str(uuid.uuid4())
        self.created_at = datetime.now(timezone.utc)
        self.tasks: list[str] = []  # task ids this agent has handled
        self.results: dict[str, AgentResult] = {}

    @property
    def identity(self) -> AgentIdentity:
        return AgentIdentity(
            agent_id=self.agent_id,
            role=self.role,
            name=self.name,
            provider=self.provider,
            model=self.model,
        )

    def record_usage(self, usage: UsageRecord) -> None:
        self.meter.add(usage)

    def usage_summary(self) -> dict:
        return self.meter.summary()

    async def execute(self, task_id: str, task: str, context: dict | None = None) -> AgentResult:
        """Execute a task. Subclasses implement ``_run``.

        The wrapper handles timing, usage recording, session tracking and
        error handling so every agent reports usage consistently.
        """
        import time

        context = context or {}
        started = time.monotonic()
        started_at = datetime.now(timezone.utc)
        self.tasks.append(task_id)

        result = AgentResult(
            agent_id=self.agent_id,
            role=self.role,
            task_id=task_id,
            status="running",
            started_at=started_at,
        )
        self.results[task_id] = result

        try:
            output, usage = await self._run(task_id, task, context)
            ended = time.monotonic()
            ended_at = datetime.now(timezone.utc)
            result.status = "completed"
            result.output = output
            result.usage = usage
            result.ended_at = ended_at
            result.duration_s = round(ended - started, 3)
            if usage:
                usage.execution_time_s = result.duration_s
                self.record_usage(usage)
            result.metadata["session_id"] = self.session_id
            return result
        except Exception as exc:  # pragma: no cover - defensive
            ended = time.monotonic()
            ended_at = datetime.now(timezone.utc)
            result.status = "failed"
            result.error = str(exc)
            result.ended_at = ended_at
            result.duration_s = round(ended - started, 3)
            result.metadata["session_id"] = self.session_id
            return result

    # ---------------------------------------------------------------- subclass hook

    async def _run(
        self, task_id: str, task: str, context: dict
    ) -> tuple[str, UsageRecord]:
        raise NotImplementedError
