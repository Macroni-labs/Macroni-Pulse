"""Tests for the experiments engine and benchmark tasks.

Offline: uses a fake provider, mock Meko adapter, and an in-memory SQLite DB.
Verifies experiment lifecycle, job states, matched baseline/optimized conditions,
persistence, and that failed/incomplete runs are retained (not excluded).
"""

from __future__ import annotations

import asyncio
import tempfile
import os

import pytest

from accounting.token_meter import TokenMeter
from accounting.usage_record import UsageRecord
from agents.agent import AgentResult
from agents.orchestrator import JobState, Orchestrator
from agents.providers.base import ProviderAdapter
from benchmark.tasks.tasks import get_task, list_tasks
from database.db import Database
from experiments.engine import Experiment, ExperimentEngine, ExperimentState
from meko import build_mock_adapter


class FakeProvider(ProviderAdapter):
    provider_name = "fake"

    def __init__(self, fail_first_call: bool = False):
        self.model = "fake-model"
        self.calls = []
        self.fail_first_call = fail_first_call
        self._called = False

    async def complete(self, messages, *, run_id, agent_id, **kwargs):
        self.calls.append((list(messages), run_id, agent_id, kwargs))
        if self.fail_first_call and not self._called:
            self._called = True
            raise RuntimeError("provider down")
        usage = UsageRecord(
            run_id=run_id,
            agent_id=agent_id,
            model=self.model,
            provider=self.provider_name,
            input_tokens=10,
            output_tokens=5,
            cached_input_tokens=2,
            total_tokens=15,
            api_cost_usd=0.001,
            execution_time_s=0.5,
            tool_calls=1,
        )
        return "fake output", usage


def _engine(tmp_path):
    db_path = os.path.join(tmp_path, "test.db")
    db = Database(db_path)
    db.init()
    meko = build_mock_adapter()
    orch = Orchestrator(provider_factory=lambda role: FakeProvider(), meko_adapter=meko)
    eng = ExperimentEngine(orchestrator=orch, database=db,
                           provider_factory=lambda role: FakeProvider())
    return eng, db, meko, orch


@pytest.mark.asyncio
async def test_experiment_baseline_runs_and_persists(tmp_path):
    eng, db, meko, orch = _engine(tmp_path)
    task = get_task("T02")
    exp = eng.create_experiment(
        task_id=task.id, condition="baseline",
        provider="fake", model="fake-model",
    )
    _, exp_task = eng.run_experiment(exp.id, task.prompt, {"repo_path": "demo_repo"})
    await exp_task

    exp = eng.get_experiment(exp.id)
    assert exp.state == ExperimentState.COMPLETED
    assert exp.meko_adapter == "meko-mock"
    assert len(exp.result) > 0

    # Persisted to SQLite.
    row = db.get_experiment(exp.id)
    assert row is not None
    assert row["condition"] == "baseline"
    assert row["task_id"] == "T02"
    assert row["state"] == "COMPLETED"

    # Usage records persisted.
    usages = db.get_usage_records(exp.id)
    assert len(usages) == 3  # researcher, implementer, reviewer
    assert usages[0]["input_tokens"] == 10

    # Agent runs persisted.
    runs = db.get_agent_runs(exp.id)
    assert len(runs) == 3
    roles = {r["role"] for r in runs}
    assert roles == {"researcher", "implementer", "reviewer"}


@pytest.mark.asyncio
async def test_matched_baseline_and_optimized_conditions(tmp_path):
    eng, db, meko, orch = _engine(tmp_path)
    task = get_task("T05")

    exp_a = eng.create_experiment(
        task_id=task.id, condition="baseline",
        provider="fake", model="fake-model",
    )
    exp_b = eng.create_experiment(
        task_id=task.id, condition="meko-optimized",
        provider="fake", model="fake-model",
    )
    _, ta = eng.run_experiment(exp_a.id, task.prompt, {"repo_path": "demo_repo"})
    _, tb = eng.run_experiment(exp_b.id, task.prompt, {"repo_path": "demo_repo"})
    await ta
    await tb

    a = eng.get_experiment(exp_a.id)
    b = eng.get_experiment(exp_b.id)
    assert a.state == ExperimentState.COMPLETED
    assert b.state == ExperimentState.COMPLETED
    # Same task, same provider/model, different condition.
    assert a.task_id == b.task_id == "T05"
    assert a.provider == b.provider == "fake"
    assert a.model == b.model == "fake-model"
    assert a.condition != b.condition


@pytest.mark.asyncio
async def test_failed_experiment_retained_not_excluded(tmp_path):
    eng, db, meko, orch = _engine(tmp_path)
    # Make the provider fail on the researcher's first call.
    failing = FakeProvider(fail_first_call=True)
    eng2 = ExperimentEngine(
        orchestrator=Orchestrator(
            provider_factory=lambda role: failing, meko_adapter=build_mock_adapter()
        ),
        database=eng.database,
        provider_factory=lambda role: failing,
    )
    task = get_task("T01")
    exp = eng2.create_experiment(
        task_id=task.id, condition="baseline",
        provider="fake", model="fake-model",
    )
    _, exp_task = eng2.run_experiment(exp.id, task.prompt, {"repo_path": "demo_repo"})
    await exp_task

    exp = eng2.get_experiment(exp.id)
    assert exp.state == ExperimentState.FAILED
    assert exp.error is not None

    # Retained in DB, not silently excluded.
    row = db.get_experiment(exp.id)
    assert row is not None
    assert row["state"] == "FAILED"
    assert row["error"] is not None


@pytest.mark.asyncio
async def test_cancel_pending_experiment(tmp_path):
    eng, db, meko, orch = _engine(tmp_path)
    task = get_task("T03")
    exp = eng.create_experiment(
        task_id=task.id, condition="baseline",
        provider="fake", model="fake-model",
    )
    assert eng.cancel_experiment(exp.id) is True
    assert eng.get_experiment(exp.id).state == ExperimentState.CANCELLED
    assert eng.cancel_experiment(exp.id) is False  # already cancelled


def test_list_tasks_returns_all_ten():
    tasks = list_tasks()
    assert len(tasks) == 10
    ids = [t.id for t in tasks]
    assert ids == [f"T{i:02d}" for i in range(1, 11)]


def test_get_task_known_and_unknown():
    t = get_task("T07")
    assert t.id == "T07"
    assert t.category == "pagination"
    assert t.seed_files  # has a seeded repo snapshot
    with pytest.raises(KeyError):
        get_task("T99")


def test_task_quality_criteria():
    t = get_task("T02")
    assert "rejects negative price" in t.quality_criteria
    assert t.prompt  # non-empty instruction given to agents
