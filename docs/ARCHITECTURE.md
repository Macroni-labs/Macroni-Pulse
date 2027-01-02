# Macroni Pulse — Architecture

**Product:** Context optimization platform for multi-agent software engineering
workflows. Reduces redundant model context consumption while preserving quality.

**Tagline:** "Do More With Fewer Tokens. Preserve Quality."

## 1. Overview

Macroni Pulse is a Python/FastAPI backend plus a React/TypeScript/Tailwind
frontend. It runs matched baseline vs. Meko-optimized experiments through three
independently identifiable agent roles (Researcher/Planner, Implementer,
Reviewer/Quality), measures token and cost consumption truthfully, evaluates
output quality, and exposes everything through a REST API and a dashboard.

The system demonstrates measurable token efficiency against a fair baseline,
using Meko as the shared persistent context layer.

## 2. Repository structure

```
macroni-pulse/
├── frontend/                 # React + TypeScript + Tailwind dashboard
│   └── src/{components,pages,services,hooks,types,utils}
├── backend/                  # Python + FastAPI
│   ├── api/                  # REST endpoints
│   ├── agents/               # 3 agent roles + providers + orchestrator
│   ├── context/              # context optimization pipeline
│   ├── meko/                 # Meko integration (real MCP + mock adapter)
│   ├── optimization/         # lite/full/ultra/off modes
│   ├── experiments/          # experiment execution + state machine
│   ├── accounting/           # token measurement + cost
│   ├── evaluation/           # quality gate
│   └── database/             # SQLite persistence
├── benchmark/                # T01-T10 tasks, results, comparison engine
├── docs/                     # all documentation
├── demo/                     # demo script
├── tests/                    # test suite
├── scripts/                  # helper scripts
├── .env.example
├── .gitignore
├── README.md
└── LICENSE
```

## 3. Component responsibilities

| Package | Responsibility |
|---------|----------------|
| `backend/api` | REST endpoints (tasks, experiments, benchmarks, agents, metrics, meko health, context preview, health). |
| `backend/agents` | Three agent roles + provider adapters (Anthropic, OpenAI) + orchestrator with job states PENDING/RUNNING/COMPLETED/FAILED/CANCELLED. |
| `backend/context` | Context optimization pipeline: classification, project analysis, Meko retrieval, relevance filtering, deduplication, summarization, token budget validation, fallback. |
| `backend/meko` | Meko port interface, real MCP adapter, programmable mock adapter, factory. |
| `backend/optimization` | Ponytail-inspired lite/full/ultra/off modes, configurable per experiment. |
| `backend/experiments` | Experiment execution engine, SQLite persistence, matched baseline/optimized conditions. |
| `backend/accounting` | UsageRecord (all fields optional, missing=None), TokenMeter aggregates, provider pricing, cost computation. |
| `backend/evaluation` | Quality gate (correctness, completeness, security, tests, code quality), quality-acceptable threshold, baseline/optimized comparison. |
| `backend/database` | SQLite schema (experiments, agent_runs, usage_records), WAL mode, survives restart. |
| `benchmark/tasks` | T01–T10 matched tasks with seeded repo snapshots and quality criteria. |
| `benchmark/results` | Savings formulas S and C, per-task comparison, aggregate summary, reproducible report. |

## 4. Data flow

1. Client submits a task via `POST /api/tasks` or an experiment via
   `POST /api/experiments`.
2. The experiment engine creates a job (PENDING) and runs it as a background
   asyncio task so the API event loop is never blocked.
3. The orchestrator runs the three agents sequentially:
   - Researcher/Planner: classifies task, retrieves Meko context (optimized
     condition only), produces a plan, saves findings to Meko.
   - Implementer: runs the context optimization pipeline (optimized condition),
     implements the change, reports usage.
   - Reviewer/Quality: independently reviews, records findings, reports usage.
4. Each agent records a `UsageRecord` (input/output/cached/total tokens, cost,
   time, tool calls, files changed, tests passed, context reuse rate).
5. The quality gate scores the output; results are persisted to SQLite.
6. Client polls `GET /api/experiments/{id}` and `GET /api/benchmarks/comparison`.

## 5. Meko integration (shared context layer)

- One shared project datapack (`macroni-pulse-demo`); every agent uses the same
  datapack.
- Real MCP-backed adapter (`McpMekoAdapter`) for live Meko; programmable
  `MockMekoAdapter` for offline tests.
- Connection validation, auth errors, timeouts, bounded retries (3 attempts),
  clear logs, graceful degradation.
- Any run through the mock/fallback is marked `meko_available=False` and is
  **never** reported as a successful Meko-enabled experiment.
- Meko's exact tool schemas are not indexed in any documentation source
  available to this build; `backend/meko/mcp_adapter.py` uses placeholder tool
  names that must be verified against https://docs.mekodata.ai before live runs.

## 6. Token accounting

All fields optional; missing provider data represented explicitly as `None`,
never fabricated:
- input_tokens, output_tokens, cached_input_tokens, total_tokens
- api_cost_usd (from provider/model pricing table)
- execution_time_s, tool_calls, files_inspected/changed, additions/deletions,
  tests_passed, existing_code_reused, context_reuse_rate

## 7. Quality gate

Dimensions: correctness, completeness, security, tests, code_quality.
Acceptance threshold 0.75 defined before examining benchmark outcomes. A
lower-token run is NOT labelled successful if it produces materially worse
quality (>10 points delta vs baseline).

## 8. Benchmark

- 10 matched tasks (T01–T10), baseline vs Meko-optimized pairs.
- Same task, repo snapshot, roles, provider/model, system instructions (except
  context strategy).
- Savings: S = ((Baseline − Optimized) / Baseline) × 100; cost analogous.
- Mean, median, spread, per-task comparison; failed runs included.

## 9. Security

- API keys never enter frontend bundles, logs, or Git history (`.env` gitignored).
- Secrets read from environment only.
- No Redis, Kubernetes, or unnecessary infrastructure; SQLite for local state.

## 10. Job states

PENDING → RUNNING → COMPLETED | FAILED | CANCELLED. Long-running operations run
as background tasks; results inspectable after server restart via SQLite.
