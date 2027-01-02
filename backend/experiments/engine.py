"""Experiment execution engine.

Runs baseline and Meko-optimized experiment conditions through the three-agent
orchestrator, persists results to SQLite, and never blocks the API event loop.

Job states: PENDING -> RUNNING -> COMPLETED | FAILED | CANCELLED.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable

from agents.agent import AgentResult
from agents.orchestrator import JobState, Orchestrator
from accounting.token_meter import TokenMeter
from accounting.usage_record import UsageRecord
from database.db import Database
from evaluation.quality import evaluate_task_output


class ExperimentState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass
class Experiment:
    id: str
    task_id: str
    condition: str  # "baseline" | "meko-optimized"
    provider: str
    model: str
    state: ExperimentState = ExperimentState.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: datetime | None = None
    ended_at: datetime | None = None
    error: str | None = None
    meko_available: bool = False
    meko_adapter: str = ""
    quality_score: float | None = None
    tests_passed: int | None = None
    tests_failed: int | None = None
    result: dict[str, Any] = field(default_factory=dict)

    def to_db_row(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "task_id": self.task_id,
            "condition": self.condition,
            "provider": self.provider,
            "model": self.model,
            "state": self.state.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "error": self.error,
            "meko_available": int(bool(self.meko_available)),
            "meko_adapter": self.meko_adapter,
            "quality_score": self.quality_score,
            "tests_passed": self.tests_passed,
            "tests_failed": self.tests_failed,
            "result_json": json.dumps(self.result, default=str),
        }


class ExperimentEngine:
    """Executes experiments (baseline and Meko-optimized) through the orchestrator.

    Each experiment runs the three agents for one task under one condition.
    Baseline and optimized runs use matched conditions (same task, repo snapshot,
    roles, provider/model, system instructions except the context strategy).
    """

    def __init__(
        self,
        orchestrator: Orchestrator,
        database: Database,
        provider_factory: Callable[[str], Any],
    ) -> None:
        self.orchestrator = orchestrator
        self.database = database
        self.provider_factory = provider_factory
        self.experiments: dict[str, Experiment] = {}
        self._tasks: dict[str, asyncio.Task] = {}

    # ---------------------------------------------------------------- experiment lifecycle

    def create_experiment(
        self,
        *,
        task_id: str,
        condition: str,
        provider: str,
        model: str,
    ) -> Experiment:
        exp = Experiment(
            id=str(uuid.uuid4()),
            task_id=task_id,
            condition=condition,
            provider=provider,
            model=model,
        )
        self.experiments[exp.id] = exp
        self.database.insert_experiment(exp.to_db_row())
        return exp

    def get_experiment(self, exp_id: str) -> Experiment | None:
        return self.experiments.get(exp_id)

    def list_experiments(self) -> list[Experiment]:
        return list(self.experiments.values())

    def cancel_experiment(self, exp_id: str) -> bool:
        exp = self.experiments.get(exp_id)
        if not exp or exp.state in {
            ExperimentState.COMPLETED,
            ExperimentState.FAILED,
            ExperimentState.CANCELLED,
        }:
            return False
        exp.state = ExperimentState.CANCELLED
        exp.ended_at = datetime.now(timezone.utc)
        self.database.update_experiment(
            exp_id, state=exp.state.value, ended_at=exp.ended_at.isoformat()
        )
        task = self._tasks.pop(exp_id, None)
        if task:
            task.cancel()
        return True

    # ---------------------------------------------------------------- execution

    def run_experiment(
        self, exp_id: str, task: str, context: dict | None = None
    ) -> tuple[str, asyncio.Task]:
        """Start an experiment in the background.

        Returns (experiment_id, asyncio_task) so callers can await completion.
        """
        exp = self.experiments.get(exp_id)
        if not exp:
            raise KeyError(f"experiment {exp_id} not found")
        if exp.state != ExperimentState.PENDING:
            raise ValueError(f"experiment {exp.id} already {exp.state.value}")

        ctx = dict(context or {})
        ctx["condition"] = exp.condition
        coro = self._execute(exp, task, ctx)
        task_ = asyncio.create_task(coro)
        self._tasks[exp_id] = task_
        return exp_id, task_

    async def _execute(self, exp: Experiment, task: str, context: dict) -> None:
        exp.state = ExperimentState.RUNNING
        exp.started_at = datetime.now(timezone.utc)
        self.database.update_experiment(
            exp.id, state=exp.state.value, started_at=exp.started_at.isoformat()
        )

        try:
            # Create a Job in the orchestrator (same id as the experiment so the
            # two are linked), then run the three agents through it.
            job = self.orchestrator.create_job(task_id=exp.task_id, condition=exp.condition)
            # Re-point the job id to the experiment id so they share one identifier.
            job.id = exp.id
            self.orchestrator.jobs[exp.id] = job
            job_id = self.orchestrator.run_job(exp.id, task, context)
            await self.orchestrator._tasks[job_id]
            job = self.orchestrator.get_job(job_id)

            exp.meko_available = job.results.get("meko_available", False)
            exp.meko_adapter = job.results.get("meko_adapter", "")
            exp.result = job.results

            # Aggregate usage across the three agents.
            meter = TokenMeter()
            agent_results: list[dict] = []
            for role_key in ("researcher", "implementer", "reviewer"):
                ar = job.agent_results.get(role_key)
                if not ar:
                    continue
                agent_results.append(
                    {
                        "agent_id": ar.agent_id,
                        "role": ar.role,
                        "status": ar.status,
                        "output": ar.output,
                        "error": ar.error,
                        "duration_s": ar.duration_s,
                    }
                )
                self.database.insert_agent_run(
                    {
                        "id": str(uuid.uuid4()),
                        "experiment_id": exp.id,
                        "agent_id": ar.agent_id,
                        "role": ar.role,
                        "status": ar.status,
                        "output": ar.output,
                        "error": ar.error,
                        "started_at": ar.started_at.isoformat() if ar.started_at else None,
                        "ended_at": ar.ended_at.isoformat() if ar.ended_at else None,
                        "duration_s": ar.duration_s,
                    }
                )
                if ar.usage:
                    meter.add(ar.usage)
                    self.database.insert_usage_record(
                        {
                            "id": str(uuid.uuid4()),
                            "experiment_id": exp.id,
                            "agent_id": ar.agent_id,
                            "run_id": exp.id,
                            "model": ar.usage.model,
                            "provider": ar.usage.provider,
                            "input_tokens": ar.usage.input_tokens,
                            "output_tokens": ar.usage.output_tokens,
                            "cached_input_tokens": ar.usage.cached_input_tokens,
                            "total_tokens": ar.usage.total_tokens_computed(),
                            "api_cost_usd": ar.usage.api_cost_usd,
                            "execution_time_s": ar.usage.execution_time_s,
                            "tool_calls": ar.usage.tool_calls,
                            "files_inspected": ar.usage.files_inspected,
                            "files_changed": ar.usage.files_changed,
                            "code_additions": ar.usage.code_additions,
                            "code_deletions": ar.usage.code_deletions,
                            "tests_passed": ar.usage.tests_passed,
                            "existing_code_reused": int(bool(ar.usage.existing_code_reused)),
                            "context_reuse_rate": ar.usage.context_reuse_rate,
                            "recorded_at": datetime.now(timezone.utc).isoformat(),
                        }
                    )

            summary = meter.summary()
            exp.tests_passed = summary.get("total_tests_passed")

            # Quality gate: evaluate the implementer's output against the task.
            implementer = job.agent_results.get("implementer")
            quality_criteria = context.get("quality_criteria", [])
            tests_total = context.get("tests_total")
            if implementer and implementer.status == "completed":
                qr = evaluate_task_output(
                    task_id=exp.task_id,
                    condition=exp.condition,
                    output=implementer.output or "",
                    tests_passed=summary.get("total_tests_passed"),
                    tests_total=tests_total,
                    quality_criteria=quality_criteria,
                    threshold=context.get(
                        "quality_threshold",
                        0.75,
                    ),
                )
                exp.quality_score = qr.overall_score
                exp.result["quality_gate"] = qr.to_dict()

            # Completed unless an agent failed or quality is unacceptable.
            if any(
                ar.status == "failed" for ar in job.agent_results.values()
            ):
                exp.state = ExperimentState.FAILED
                exp.error = "one or more agents failed"
            elif implementer and exp.quality_score is not None and exp.quality_score < 0.75:
                exp.state = ExperimentState.COMPLETED
                exp.error = "quality below acceptance threshold"
            else:
                exp.state = ExperimentState.COMPLETED

        except asyncio.CancelledError:
            exp.state = ExperimentState.CANCELLED
            exp.ended_at = datetime.now(timezone.utc)
            raise
        except Exception as exc:  # pragma: no cover - defensive
            exp.state = ExperimentState.FAILED
            exp.error = str(exp.error or str(exc))
        else:
            exp.ended_at = datetime.now(timezone.utc)
        finally:
            exp.ended_at = exp.ended_at or datetime.now(timezone.utc)
            self.database.update_experiment(
                exp.id,
                state=exp.state.value,
                ended_at=exp.ended_at.isoformat(),
                error=exp.error,
                meko_available=int(bool(exp.meko_available)),
                meko_adapter=exp.meko_adapter,
                quality_score=exp.quality_score,
                tests_passed=exp.tests_passed,
                result_json=json.dumps(exp.result, default=str),
            )
            self._tasks.pop(exp.id, None)
