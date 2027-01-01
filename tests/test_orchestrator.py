"""Tests for the three-agent orchestrator.

Offline: uses a fake provider and the mock Meko adapter. Verifies that each
agent is independently identifiable, runs sequentially, reports its own usage,
and that job states transition correctly. Partial failures are handled.
"""

from __future__ import annotations

import pytest

from accounting.token_meter import TokenMeter
from accounting.usage_record import UsageRecord
from agents.agent import BaseAgent, AgentResult
from agents.orchestrator import JobState, Orchestrator
from meko import build_mock_adapter


class FakeProvider:
    """Deterministic fake provider returning canned text + usage."""

    def __init__(self, model="test-model", provider="test"):
        self.model = model
        self._provider_name = provider
        self.calls = []

    async def complete(self, messages, *, run_id, agent_id, **kwargs):
        self.calls.append((list(messages), run_id, agent_id, kwargs))
        text = "fake response for: " + messages[-1]["content"][:40]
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
        return text, usage

    @property
    def provider_name(self):
        return self._provider_name


@pytest.mark.asyncio
async def test_orchestrator_run_job_all_agents_complete():
    meko = build_mock_adapter()
    prov = FakeProvider()
    orch = Orchestrator(provider_factory=lambda role: prov, meko_adapter=meko)

    job = orch.create_job(task_id="task-1", condition="baseline")
    orch.run_job(job_id=job.id, task="Add input validation to a function")

    # Wait for the background task to complete.
    await orch._tasks[job.id]

    job = orch.get_job(job.id)
    assert job.state == JobState.COMPLETED
    assert "researcher" in job.agent_results
    assert "implementer" in job.agent_results
    assert "reviewer" in job.agent_results

    # Each agent independently identifiable with its own agent id.
    res = job.agent_results["researcher"]
    imp = job.agent_results["implementer"]
    rev = job.agent_results["reviewer"]
    assert res.agent_id.startswith("agent-researcher-")
    assert imp.agent_id.startswith("agent-implementer-")
    assert rev.agent_id.startswith("agent-reviewer-")
    assert len({res.agent_id, imp.agent_id, rev.agent_id}) == 3

    # Each agent reports its own usage.
    assert res.usage.input_tokens == 10
    assert imp.usage.total_tokens == 15
    assert rev.usage.api_cost_usd == 0.001

    # Three provider calls (one per agent).
    assert len(prov.calls) == 3

    # Meko activity recorded (mock adapter calls).
    assert meko.calls, "expected Meko calls to be recorded"


@pytest.mark.asyncio
async def test_orchestrator_meko_mock_adapter_flag():
    meko = build_mock_adapter()
    prov = FakeProvider()
    orch = Orchestrator(provider_factory=lambda role: prov, meko_adapter=meko)

    job = orch.create_job(task_id="task-2", condition="meko-optimized")
    orch.run_job(job_id=job.id, task="Do something")
    await orch._tasks[job.id]

    job = orch.get_job(job.id)
    assert job.state == JobState.COMPLETED
    # Executed through the mock adapter -> not a live Meko run.
    assert job.results["meko_adapter"] == "meko-mock"


@pytest.mark.asyncio
async def test_orchestrator_researcher_failure_marks_job_failed():
    class FailingProvider:
        model = "x"

        @property
        def provider_name(self):
            return "test"

        async def complete(self, messages, *, run_id, agent_id, **kwargs):
            raise RuntimeError("researcher down")

    meko = build_mock_adapter()
    orch = Orchestrator(provider_factory=lambda role: FailingProvider(), meko_adapter=meko)
    job = orch.create_job(task_id="task-3", condition="baseline")
    orch.run_job(job_id=job.id, task="Do something")
    await orch._tasks[job.id]

    job = orch.get_job(job.id)
    assert job.state == JobState.FAILED
    assert job.error is not None


@pytest.mark.asyncio
async def test_orchestrator_list_and_cancel():
    meko = build_mock_adapter()
    prov = FakeProvider()
    orch = Orchestrator(provider_factory=lambda role: prov, meko_adapter=meko)

    job = orch.create_job(task_id="task-c", condition="baseline")
    assert orch.get_job(job.id).state == JobState.PENDING
    assert len(orch.list_jobs()) == 1

    # Cancel a PENDING job before it runs.
    assert orch.cancel_job(job.id) is True
    assert orch.get_job(job.id).state == JobState.CANCELLED

    # Cannot cancel twice.
    assert orch.cancel_job(job.id) is False


def test_agent_base_usage_and_identity():
    meter = TokenMeter()
    agent = BaseAgent(
        role="reviewer", name="Reviewer", provider="anthropic",
        model="claude-sonnet-5-6", agent_id="agent-fixed",
        meter=meter,
    )
    assert agent.agent_id == "agent-fixed"
    assert agent.role == "reviewer"
    assert agent.identity.role == "reviewer"
    assert agent.identity.model == "claude-sonnet-5-6"
    assert agent.session_id  # unique session

    usage = UsageRecord(
        run_id="r1", agent_id="agent-fixed", model="claude-sonnet-5-6",
        provider="anthropic", input_tokens=7, output_tokens=3,
    )
    agent.record_usage(usage)
    s = agent.usage_summary()
    assert s["total_input_tokens"] == 7
    assert s["total_tokens"] == 10
    assert s["record_count"] == 1


def test_meter_missing_data_explicit_none():
    meter = TokenMeter()
    meter.add(UsageRecord(run_id="r1", agent_id="a1", model="m", provider="p"))
    s = meter.summary()
    assert s["total_input_tokens"] is None
    assert s["total_cost_usd"] is None
    assert s["total_tokens"] is None
