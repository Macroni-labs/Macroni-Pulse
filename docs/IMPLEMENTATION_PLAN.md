# Macroni Pulse — Implementation Plan

**Date:** 2026-12-31  
**Status:** Planning complete, implementation starting at Milestone 1  
**Priority order (competition rule):**
1. Working Meko integration
2. Three independently identifiable agents
3. Fair baseline and optimized conditions
4. Accurate token measurement
5. At least 10 matched benchmark pairs
6. Comparable output quality
7. Reproducible evidence
8. Clear demonstration
9. Dashboard polish
10. Optional enhancements

## Milestone 1 — Repository audit & technical feasibility (DONE)
- [x] Inspected empty working directory and ponytail reference (`/Users/mavendrasingh/ponytail-1`, MIT v5.4.0)
- [x] Confirmed environment: Python 3.14.8, Node 22.19.0, pip, claude CLI
- [x] Confirmed Meko docs not indexed anywhere available; Meko adapter will be abstract + mock
- [x] Created `docs/INITIAL_AUDIT.md`
- [x] Created `docs/IMPLEMENTATION_PLAN.md` (this file)
- [x] Initialized git repo on `main`, created directory structure

## Milestone 2 — Meko proof of concept
- Create `backend/meko/` package:
  - `adapter.py` — abstract Meko port interface (search context, retrieve memories, add knowledge, retrieve docs, share knowledge, record conversation/artifact, record token usage)
  - `mcp_adapter.py` — real MCP client implementation (connect, auth, timeouts, bounded retry, clear logs, graceful degradation)
  - `mock_adapter.py` — offline mock for tests (records calls, returns programmable responses, never pretends success on failure)
  - `factory.py` — selects real vs mock based on `MEKO_ENABLED`/`MEKO_URL`; raises loudly on auth/connection errors
- One shared project datapack name constant; every agent uses the same datapack
- Connection validation endpoint `GET /api/meko/health`
- Tests: missing credentials, auth error, timeout, retry bounds, mock success/failure, graceful degradation

## Milestone 3 — Token measurement & provider adapters
- `backend/accounting/`: `token_meter.py` (input/output/cached/total tokens, cost, execution time, tool calls, files inspected/changed, additions/deletions, tests passed, code reused, context reuse rate), `cost.py` (provider/model pricing table), `usage_record.py` typed model
- `backend/agents/providers/`: Anthropic Claude adapter + OpenAI adapter; missing data represented explicitly (`null`), never fabricated
- `GET /api/metrics` endpoint
- Tests: missing API keys, provider timeouts, invalid model responses, incorrect usage metadata

## Milestone 4 — Three-agent orchestration
- `backend/agents/`: `agent.py` base (run ID, identity, task, session tracking, measurable usage), `researcher.py`, `implementer.py`, `reviewer.py`
- Each agent: own run ID, own task, own usage report; independently identifiable
- Orchestrator: job states PENDING/RUNNING/COMPLETED/FAILED/CANCELLED; non-blocking (background jobs, no event-loop blocking)
- Separate experiment configs to distinguish baseline vs Meko-enabled execution
- Tests: agent orchestration, partial agent failures, job state transitions

## Milestone 5 — Baseline experiment pipeline
- `backend/experiments/`: experiment execution, SQLite persistence (survives restart), job queue
- `benchmark/tasks/`: T01–T10 task definitions (architecture explanation, input validation, API bug fix, auth feature, DB migration, service refactor, API pagination, caching, unit tests, new module)
- Baseline condition: same task, same repo snapshot, same roles/provider/model/system instructions, no Meko context strategy
- Tests: experiment execution, failed/incomplete runs retained (not silently excluded)

## Milestone 6 — Meko-optimized experiment pipeline
- Meko-enabled condition: same matched conditions as baseline + Meko context retrieval/selection/summarization/dedup
- Context reuse rate tracked; Meko activity status recorded per experiment
- Tests: failed experiments, Meko outage mid-run, partial agent failures

## Milestone 7 — Context optimization mechanisms
- `backend/context/` and `backend/optimization/`:
  - Task classification, project context analysis, Meko retrieval, relevance filtering, context deduplication (preserve constraints + source refs), summarization (preserve requirements/constraints/security/interfaces/deps/file refs/limitations), token budget validation (configurable per agent/task, never blind truncation, explain limitation), fallback strategy
- Lite/full/ultra/off optimization modes configurable per experiment (Ponytail-inspired)
- Tests: relevance filtering, deduplication, summarization, token budgets, empty/excessive context, duplicate memories

## Milestone 8 — Quality evaluation & benchmark
- `backend/evaluation/`: quality gate (functional tests, requirement completeness, correctness, security, code quality, regression), quality acceptance threshold defined before examining outcomes
- `benchmark/`: baseline + optimized results, at least 10 matched pairs, per-task comparison, token/cost savings formula `S = ((Baseline - Optimized) / Baseline) * 100`, mean/median/spread, failed runs included
- Reproducible benchmark report; no fabricated numbers
- Tests: quality gate, persistence

## Milestone 9 — Analytics dashboard (React, TypeScript, Tailwind)
- `frontend/`: pages — Overview, Context Optimizer, Agents, Experiments, Benchmarks, Token Analytics, Meko Memory, Code Quality, Settings
- Overview: real values only, empty states when no data, no illustrative values
- Context optimizer: submitted task, retrieved memories/knowledge, selected/removed context, budget, final package, execution status
- Agent page: identity, provider, model, session, task, status, tokens, cost, time, tool usage
- Benchmark page: side-by-side baseline vs optimized
- Memory page: real Meko-retrieved memories only
- Tests: API endpoints (via backend test client)

## Milestone 10 — Testing, documentation & competition demo
- Full test suite run (all milestone tests)
- Docs: `README.md`, `ARCHITECTURE.md`, `MEKO_INTEGRATION.md`, `PONYTAIL_INTEGRATION.md`, `BENCHMARK_METHODOLOGY.md`, `SECURITY.md`, `INSTALLATION.md`, `COMPETITION_SUBMISSION.md`, `demo/DEMO_SCRIPT.md`
- `demo/DEMO_SCRIPT.md`: reproducible demo walkthrough
- Commit logically grouped changes

## Repository structure (final)

```
macroni-pulse/
├── frontend/                 # React + TypeScript + Tailwind dashboard
│   └── src/{components,pages,services,hooks,types,utils}
├── backend/                  # Python + FastAPI
│   ├── api/                  # REST endpoints
│   ├── agents/               # 3 agent roles + providers + orchestration
│   ├── context/              # context optimization pipeline
│   ├── meko/                 # Meko integration (real + mock adapter)
│   ├── optimization/         # lite/full/ultra/off modes, dedup, summarization
│   ├── experiments/          # experiment execution + job queue
│   ├── accounting/           # token measurement + cost
│   ├── evaluation/           # quality gate
│   └── database/             # SQLite schema + persistence
├── benchmark/                # tasks, baseline, optimized, results
├── docs/                     # all documentation
├── tests/                    # test suite
├── demo/                     # demo script
├── scripts/                  # helper scripts
├── .env.example
├── .gitignore
├── README.md
└── LICENSE
```

## Verification rule

Do not report a feature as completed until it works and has been verified by tests. No fabricated token savings, benchmarks, quality scores, or Meko capabilities.
