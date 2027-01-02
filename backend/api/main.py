"""FastAPI application factory for Macroni Pulse.

Endpoints:
  POST   /api/tasks
  POST   /api/experiments
  POST   /api/experiments/{id}/run
  GET    /api/experiments
  GET    /api/experiments/{id}
  GET    /api/benchmarks/summary
  GET    /api/benchmarks/comparison
  GET    /api/agents
  GET    /api/agents/{id}/usage
  GET    /api/metrics
  GET    /api/context/preview
  GET    /api/meko/health
  GET    /api/health
"""

from __future__ import annotations

import uuid

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agents.orchestrator import JobState
from agents.providers.base import ProviderAdapter
from experiments.engine import ExperimentState, ExperimentEngine, Orchestrator
from context.pipeline import optimize_context
from meko import build_adapter
from optimization.modes import is_valid_mode
from accounting.token_meter import TokenMeter
from accounting.usage_record import UsageRecord
from evaluation.quality import QUALITY_ACCEPTANCE_THRESHOLD
from database.db import Database

# --------------------------------------------------------------------------- #
# shared instances
# --------------------------------------------------------------------------- #
db = Database()
meko = build_adapter()  # mock by default; real when MEKO_ENABLED=true
meter = TokenMeter()


class _PassthroughProvider(ProviderAdapter):
    """Synthetic provider so the HTTP API can run experiments without live keys."""

    provider_name = "synthetic"

    def __init__(self, model: str = "synthetic-model"):
        self.model = model

    async def complete(self, messages, *, run_id, agent_id, **kwargs):
        u = UsageRecord(
            run_id=run_id, agent_id=agent_id, model=self.model,
            provider=self.provider_name, input_tokens=100, output_tokens=50,
            cached_input_tokens=20, total_tokens=150, api_cost_usd=0.003,
            execution_time_s=2.0, tool_calls=3,
        )
        return "synthetic implementation", u


orch = Orchestrator(
    provider_factory=lambda role: _PassthroughProvider(), meko_adapter=meko,
)
eng = ExperimentEngine(orchestrator=orch, database=db,
                       provider_factory=lambda role: _PassthroughProvider())


# --------------------------------------------------------------------------- #
# request / response models
# --------------------------------------------------------------------------- #
class TaskSubmit(BaseModel):
    task: str = Field(..., description="Natural-language task description")
    task_category: str | None = Field(None, description="Optional category hint")
    repo_path: str = Field(".", description="Repository path to analyze")
    optimization_mode: str = Field("full", description="lite|full|ultra|off")
    token_budget: int | None = Field(None, description="Context token budget")


class ExperimentSubmit(BaseModel):
    task_id: str = Field(..., description="Benchmark task id (e.g. T02)")
    condition: str = Field("baseline", description="baseline | meko-optimized")
    provider: str = Field("anthropic", description="anthropic | openai")
    model: str = Field("claude-sonnet-5-6", description="Model name")
    quality_criteria: list[str] = Field(default_factory=list)
    tests_total: int | None = None
    quality_threshold: float = QUALITY_ACCEPTANCE_THRESHOLD


# --------------------------------------------------------------------------- #
# app
# --------------------------------------------------------------------------- #
app = FastAPI(title="Macroni Pulse", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize DB on startup
@app.on_event("startup")
def _init_db():
    db.init()


# --------------------------------------------------------------------------- #
# health
# --------------------------------------------------------------------------- #
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/meko/health")
async def meko_health():
    health = await meko.validate_connection()
    return {
        "reachable": health.reachable,
        "authenticated": health.authenticated,
        "datapack_id": health.datapack_id,
        "adapter": meko.name,
        "error": health.error,
        "latency_ms": health.latency_ms,
    }


# --------------------------------------------------------------------------- #
# tasks
# --------------------------------------------------------------------------- #
@app.post("/api/tasks")
async def submit_task(body: TaskSubmit):
    """Run the context optimization pipeline and return a preview (no agent execution)."""
    if not is_valid_mode(body.optimization_mode):
        raise HTTPException(status_code=400, detail="invalid optimization_mode")
    package = await optimize_context(
        task=body.task,
        task_id=str(uuid.uuid4()),
        meko=meko,
        task_category=body.task_category,
        token_budget=body.token_budget,
        repo_path=body.repo_path,
    )
    return package.to_dict()


@app.get("/api/context/preview")
async def context_preview(task: str, task_category: str | None = None):
    """Lightweight context preview for a task."""
    package = await optimize_context(
        task=task, task_id=str(uuid.uuid4()), meko=meko,
        task_category=task_category,
    )
    return package.to_dict()


# --------------------------------------------------------------------------- #
# experiments
# --------------------------------------------------------------------------- #
@app.post("/api/experiments")
def create_experiment(body: ExperimentSubmit):
    exp = eng.create_experiment(
        task_id=body.task_id, condition=body.condition,
        provider=body.provider, model=body.model,
    )
    return {"experiment_id": exp.id, "state": exp.state.value}


@app.post("/api/experiments/{experiment_id}/run")
async def run_experiment(experiment_id: str):
    row = db.get_experiment(experiment_id)
    if not row:
        raise HTTPException(status_code=404, detail="experiment not found")
    exp = eng.get_experiment(experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail="experiment not found in engine")
    if exp.state != ExperimentState.PENDING:
        raise HTTPException(status_code=409, detail=f"experiment already {exp.state.value}")

    task = f"Implement benchmark task {exp.task_id}"
    context = {
        "condition": exp.condition,
        "repo_path": ".",
        "quality_criteria": [],
        "tests_total": None,
        "quality_threshold": QUALITY_ACCEPTANCE_THRESHOLD,
    }
    _, task_ = eng.run_experiment(experiment_id, task, context)
    await task_
    exp = eng.get_experiment(experiment_id)
    return {
        "experiment_id": exp.id,
        "state": exp.state.value,
        "quality_score": exp.quality_score,
        "meko_available": exp.meko_available,
        "meko_adapter": exp.meko_adapter,
    }


@app.get("/api/experiments")
def list_experiments():
    return db.list_experiments()


@app.get("/api/experiments/{experiment_id}")
def get_experiment(experiment_id: str):
    row = db.get_experiment(experiment_id)
    if not row:
        raise HTTPException(status_code=404, detail="experiment not found")
    return {
        "experiment": row,
        "agent_runs": db.get_agent_runs(experiment_id),
        "usage_records": db.get_usage_records(experiment_id),
    }


# --------------------------------------------------------------------------- #
# benchmarks
# --------------------------------------------------------------------------- #
@app.get("/api/benchmarks/summary")
def benchmarks_summary():
    from benchmark.results.comparison import build_summary, TaskComparison
    rows = db.list_experiments(limit=1000)
    # pair baseline vs meko-optimized by task_id
    by_task: dict[str, dict[str, dict]] = {}
    for r in rows:
        by_task.setdefault(r["task_id"], {})[r["condition"]] = r
    pairs = []
    for task_id, conds in by_task.items():
        if "baseline" in conds and "meko-optimized" in conds:
            b = conds["baseline"]; o = conds["meko-optimized"]
            pairs.append(TaskComparison(
                task_id=task_id,
                baseline_tokens=b.get("result_json") and None,
                optimized_tokens=o.get("result_json") and None,
                baseline_cost=None, optimized_cost=None,
                baseline_latency_s=None, optimized_latency_s=None,
                baseline_quality=b.get("quality_score"),
                optimized_quality=o.get("quality_score"),
                quality_acceptable=(o.get("quality_score") or 0) >= QUALITY_ACCEPTANCE_THRESHOLD,
                baseline_passed=b.get("state") == "COMPLETED",
                optimized_passed=o.get("state") == "COMPLETED",
                baseline_failed=b.get("state") == "FAILED",
                optimized_failed=o.get("state") == "FAILED",
            ))
    summary = build_summary(pairs)
    return summary.to_dict()


@app.get("/api/benchmarks/comparison")
def benchmarks_comparison():
    return benchmarks_summary()


# --------------------------------------------------------------------------- #
# agents / usage
# --------------------------------------------------------------------------- #
@app.get("/api/agents")
def list_agents():
    return {
        "agents": [
            {"agent_id": "researcher", "role": "researcher", "name": "Researcher / Planner"},
            {"agent_id": "implementer", "role": "implementer", "name": "Implementer"},
            {"agent_id": "reviewer", "role": "reviewer", "name": "Reviewer / Quality"},
        ]
    }


@app.get("/api/agents/{agent_id}/usage")
def agent_usage(agent_id: str):
    return {"agent_id": agent_id, "summary": meter.summary()}


# --------------------------------------------------------------------------- #
# metrics
# --------------------------------------------------------------------------- #
@app.get("/api/metrics")
def metrics():
    return meter.summary()
