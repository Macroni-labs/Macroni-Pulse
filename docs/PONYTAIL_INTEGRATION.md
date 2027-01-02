# Macroni Pulse — Ponytail Integration

## Source examined

- Repository: https://github.com/DietrichGebert/ponytail
- Local checkout: `/Users/mavendrasingh/ponytail-1`
- Version: 5.4.0 (`package.json`, `__init__.py`, `plugin.yaml`)
- License: MIT — copyright Dietrich Gebert. Required copyright and licence
  notices are preserved below; Macroni Pulse does not claim authorship of
  copied or adapted code.

## Reused / adapted components

| Capability | Ponytail source | How Macroni Pulse uses it | Macroni Pulse file |
|------------|-----------------|---------------------------|--------------------|
| Minimal-change engineering | `skills/ponytail/SKILL.md`, `AGENTS.md` | Smallest complete change, stdlib-first, one test per non-trivial branch/loop/parser/security | All backend code; this document |
| Optimization modes (lite/full/ultra/off) | `skills/ponytail/SKILL.md` "Levels" table; `__init__.py` `RUNTIME_MODES` | Per-experiment configurable modes; OFF disables optimization instructions | `backend/optimization/modes.py` |
| Repository intelligence | Ponytail ladder (does it need to exist / already in codebase / stdlib / dependency / one line / minimum code) | `analyze_project()`: structure analysis, dependency inventory, entry points, test dirs | `backend/context/pipeline.py` |
| Usage tracking | Ponytail "band" metrics (`hooks/band/metrics.ts`): input/output/cached tokens, cost, agent time, tool calls, reuse rate | `UsageRecord` + `TokenMeter`: all band metrics plus tests passed, code changes, context reuse rate | `backend/accounting/` |
| Benchmark harness | `benchmarks/agentic/run.py`, `tasks.py`, `judge.py`, `complete.py` | Isolated matched runs, `--selftest` instrument validation (good passes / bad caught), kept workspaces for offline rescoring, per-task comparison, quality gate | `benchmark/`, `backend/experiments/`, `backend/evaluation/` |
| Session & subagent usage accounting | Ponytail band/session tracking | Each agent has own run ID, agent id, session, usage report | `backend/agents/agent.py` |

## Newly developed Macroni Pulse functionality

- Meko integration port + MCP/mock adapters + factory (`backend/meko/`)
- Context optimization pipeline (classification, retrieval, filtering,
  dedup, summarization, token budget, fallback) (`backend/context/`)
- Quality gate + quality-acceptable threshold (`backend/evaluation/`)
- Experiment state machine + SQLite persistence (`backend/experiments/`,
  `backend/database/`)
- FastAPI API layer (`backend/api/`, planned)
- React/Tailwind dashboard (`frontend/`, planned)
- 10 matched benchmark tasks T01–T10 (`benchmark/tasks/`)

## Dependency and runtime changes

- No new production runtime dependencies beyond FastAPI/Pydantic/httpx.
- Optional `anthropic` and `openai` SDKs for live provider adapters.
- No Redis, Kubernetes, or unnecessary infrastructure (Ponytail comparison).
- Node.js only for the frontend.

## Licence and copyright notices

Ponytail is MIT licensed, copyright Dietrich Gebert
(https://github.com/DietrichGebert/ponytail). Macroni Pulse adapts the
concepts listed above; adapted components retain Ponytail's MIT licence and
attribution. Macroni Pulse's own code is separately licensed (see LICENSE).

## What Macroni Pulse does NOT claim

- Ponytail's published benchmark results are **not** Macroni Pulse results.
- Macroni Pulse does not copy Ponytail's dashboard implementation without
  understanding its dependencies and licence requirements.
- Macroni Pulse does not install all Ponytail plugins/hooks or introduce
  competing runtimes; only the subset supporting the competition objective is
  adopted.
