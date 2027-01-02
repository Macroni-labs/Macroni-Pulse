"""API endpoint tests.

Uses FastAPI's TestClient with a temporary SQLite DB and a fresh engine so
tests are isolated and offline (mock Meko, synthetic provider).
"""

from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

import api.main as api_main


@pytest.fixture
def client():
    """TestClient backed by a temp DB and fresh engine."""
    tmpdb = os.path.join(tempfile.mkdtemp(), "test.db")
    db = api_main.Database(tmpdb)
    db.init()
    api_main.db = db

    from experiments.engine import ExperimentEngine, Orchestrator
    from agents.providers.base import ProviderAdapter
    from meko import build_adapter

    class _FakeProv(ProviderAdapter):
        provider_name = "fake"
        def __init__(self): self.model = "fake-model"
        async def complete(self, messages, *, run_id, agent_id, **kwargs):
            from accounting.usage_record import UsageRecord
            u = UsageRecord(run_id=run_id, agent_id=agent_id, model=self.model,
                            provider=self.provider_name, input_tokens=100,
                            output_tokens=50, cached_input_tokens=20,
                            total_tokens=150, api_cost_usd=0.003,
                            execution_time_s=2.0, tool_calls=3)
            return "synthetic implementation", u

    orch = Orchestrator(provider_factory=lambda r: _FakeProv(), meko_adapter=build_adapter())
    eng = ExperimentEngine(orchestrator=orch, database=db,
                           provider_factory=lambda r: _FakeProv())
    api_main.eng = eng
    api_main.meko = build_adapter()

    with TestClient(api_main.app) as tc:
        yield tc


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_meko_health(client):
    r = client.get("/api/meko/health")
    assert r.status_code == 200
    body = r.json()
    assert body["adapter"] == "meko-mock"
    assert "reachable" in body


def test_agents(client):
    r = client.get("/api/agents")
    assert r.status_code == 200
    roles = {a["role"] for a in r.json()["agents"]}
    assert roles == {"researcher", "implementer", "reviewer"}


def test_metrics(client):
    r = client.get("/api/metrics")
    assert r.status_code == 200
    assert "record_count" in r.json()


def test_context_preview(client):
    r = client.get("/api/context/preview", params={"task": "add pagination"})
    assert r.status_code == 200
    body = r.json()
    assert "task_category" in body
    assert "selected_items" in body


def test_experiment_create_and_run(client):
    r = client.post("/api/experiments", json={
        "task_id": "T02",
        "condition": "baseline",
        "provider": "fake",
        "model": "fake-model",
    })
    assert r.status_code == 200
    exp_id = r.json()["experiment_id"]

    # run it
    r = client.post(f"/api/experiments/{exp_id}/run")
    assert r.status_code == 200
    body = r.json()
    assert body["experiment_id"] == exp_id
    assert body["state"] == "COMPLETED"
    assert body["meko_adapter"] == "meko-mock"
    assert body["meko_available"] is False  # baseline -> no Meko


def test_experiment_list_and_get(client):
    client.post("/api/experiments", json={
        "task_id": "T01", "condition": "baseline",
        "provider": "fake", "model": "fake-model",
    })
    r = client.get("/api/experiments")
    assert r.status_code == 200
    assert len(r.json()) >= 1

    exp_id = r.json()[0]["id"]
    r = client.get(f"/api/experiments/{exp_id}")
    assert r.status_code == 200
    body = r.json()
    assert "experiment" in body
    assert "agent_runs" in body
    assert "usage_records" in body


def test_benchmarks_summary_empty(client):
    r = client.get("/api/benchmarks/comparison")
    assert r.status_code == 200
    assert r.json()["total_pairs"] == 0
