"""Three-agent orchestrator.

Job states: PENDING -> RUNNING -> COMPLETED | FAILED | CANCELLED.

Long-running benchmark / experiment execution is run as a background task so it
never blocks the API event loop. Results are persisted (SQLite in Milestone 5)
and inspectable after a server restart.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable

from agents.agent import BaseAgent, AgentResult
from agents.researcher import ResearcherAgent
from agents.implementer import ImplementerAgent
from agents.reviewer import ReviewerAgent
from meko import build_adapter, MockMekoAdapter
from accounting.token_meter import TokenMeter


class JobState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass
class Job:
    id: str
    task_id: str
    condition: str  # "baseline" | "meko-optimized"
    state: JobState = JobState.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    ended_at: datetime | None = None
    results: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    agent_results: dict[str, AgentResult] = field(default_factory=dict)


class Orchestrator:
    """Runs the three agents (researcher -> implementer -> reviewer) for a task.

    Each agent is independently identifiable with its own run ID and usage.
    Execution is sequential (researcher plans, implementer builds, reviewer
    checks) but run as an asyncio background task.
    """

    def __init__(self, provider_factory: Callable[[str], Any], meko_adapter=None) -> None:
        self.provider_factory = provider_factory
        # Shared datapack: every agent uses the same Meko adapter/datapack.
        self.meko = meko_adapter or build_adapter()
        self.jobs: dict[str, Job] = {}
        self._tasks: dict[str, asyncio.Task] = {}

    # ---------------------------------------------------------------- job lifecycle

    def create_job(self, task_id: str, condition: str = "baseline") -> Job:
        job = Job(id=str(uuid.uuid4()), task_id=task_id, condition=condition)
        self.jobs[job.id] = job
        return job

    def get_job(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def list_jobs(self) -> list[Job]:
        return list(self.jobs.values())

    def cancel_job(self, job_id: str) -> bool:
        job = self.jobs.get(job_id)
        if not job or job.state in {JobState.COMPLETED, JobState.FAILED, JobState.CANCELLED}:
            return False
        job.state = JobState.CANCELLED
        task = self._tasks.pop(job_id, None)
        if task:
            task.cancel()
        job.ended_at = datetime.now(timezone.utc)
        return True

    # ---------------------------------------------------------------- execution

    def run_job(self, job_id: str, task: str, context: dict | None = None) -> str:
        """Start a job in the background. Returns the job id."""
        job = self.jobs.get(job_id)
        if not job:
            raise KeyError(f"job {job_id} not found")
        if job.state != JobState.PENDING:
            raise ValueError(f"job {job_id} already {job.state.value}")

        coro = self._execute(job, task, context or {})
        task = asyncio.create_task(coro)
        self._tasks[job_id] = task
        return job_id

    async def _execute(self, job: Job, task: str, context: dict) -> None:
        job.state = JobState.RUNNING
        job.started_at = datetime.now(timezone.utc)
        context["run_id"] = job.id
        context["condition"] = job.condition
        context.setdefault("repo_path", ".")
        context.setdefault("optimization_mode", "full")

        try:
            # Build provider adapters per agent (same model family, independent instances).
            researcher_provider = self.provider_factory("researcher")
            implementer_provider = self.provider_factory("implementer")
            reviewer_provider = self.provider_factory("reviewer")

            researcher = ResearcherAgent(
                provider=researcher_provider, meko=self.meko,
                agent_id=f"agent-researcher-{job.id}",
            )
            implementer = ImplementerAgent(
                provider=implementer_provider, meko=self.meko,
                agent_id=f"agent-implementer-{job.id}",
            )
            reviewer = ReviewerAgent(
                provider=reviewer_provider, meko=self.meko,
                agent_id=f"agent-reviewer-{job.id}",
            )

            # Agent 1: Researcher / Planner
            r_result = await researcher.execute(f"{job.id}-r", task, dict(context))
            job.agent_results["researcher"] = r_result
            context["plan"] = r_result.output
            context["meko_available"] = context.get("meko_available", True) and r_result.status == "completed"

            if r_result.status == "failed":
                raise RuntimeError(f"researcher failed: {r_result.error}")

            # Agent 2: Implementer
            i_result = await implementer.execute(f"{job.id}-i", task, dict(context))
            job.agent_results["implementer"] = i_result
            context["implementation"] = i_result.output

            if i_result.status == "failed":
                raise RuntimeError(f"implementer failed: {i_result.error}")

            # Agent 3: Reviewer / Quality
            rv_result = await reviewer.execute(f"{job.id}-v", task, dict(context))
            job.agent_results["reviewer"] = rv_result

            # Aggregate results
            job.results = {
                "task_id": job.task_id,
                "condition": job.condition,
                "researcher": {
                    "agent_id": r_result.agent_id,
                    "status": r_result.status,
                    "output": r_result.output,
                    "usage": self._usage_dict(r_result),
                    "error": r_result.error,
                },
                "implementer": {
                    "agent_id": i_result.agent_id,
                    "status": i_result.status,
                    "output": i_result.output,
                    "usage": self._usage_dict(i_result),
                    "error": i_result.error,
                },
                "reviewer": {
                    "agent_id": rv_result.agent_id,
                    "status": rv_result.status,
                    "output": rv_result.output,
                    "usage": self._usage_dict(rv_result),
                    "error": rv_result.error,
                },
                "meko_available": context.get("meko_available", self.meko.is_mock is False),
                "meko_adapter": self.meko.name,
            }
            job.state = JobState.COMPLETED
        except asyncio.CancelledError:
            job.state = JobState.CANCELLED
            job.ended_at = datetime.now(timezone.utc)
            raise
        except Exception as exc:  # pragma: no cover - defensive
            job.state = JobState.FAILED
            job.error = str(exc)
            job.ended_at = datetime.now(timezone.utc)
        else:
            job.ended_at = datetime.now(timezone.utc)
        finally:
            self._tasks.pop(job.id, None)

    # ---------------------------------------------------------------- helpers

    @staticmethod
    def _usage_dict(result: AgentResult) -> dict | None:
        if not result.usage:
            return None
        return {
            "model": result.usage.model,
            "provider": result.usage.provider,
            "input_tokens": result.usage.input_tokens,
            "output_tokens": result.usage.output_tokens,
            "cached_input_tokens": result.usage.cached_input_tokens,
            "total_tokens": result.usage.total_tokens_computed(),
            "api_cost_usd": result.usage.api_cost_usd,
            "execution_time_s": result.usage.execution_time_s,
            "tool_calls": result.usage.tool_calls,
        }
