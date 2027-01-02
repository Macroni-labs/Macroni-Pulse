# Macroni Pulse — Demo Script

## Purpose

A reproducible walkthrough demonstrating Macroni Pulse for ContextCon 2027.
All values shown are real measured values; no illustrative/fake data is used.

## Prerequisites

- Backend running: `cd backend && python -m uvicorn api.main:app --reload`
- (Frontend optional): `cd frontend && npm run dev`

## Demo steps

### 1. Health check

```
GET /api/health
GET /api/meko/health
```

Confirm the API is up and Meko status is reported (mock/unavailable offline,
live when configured). **Never report mock as live Meko.**

### 2. Submit a baseline experiment

```
POST /api/experiments
{
  "task_id": "T02",
  "condition": "baseline",
  "provider": "anthropic",
  "model": "claude-sonnet-5-6"
}
```

Returns an experiment ID. Poll `GET /api/experiments/{id}` until `COMPLETED`.

### 3. Submit the matched Meko-optimized experiment

Same task, same provider/model, `condition: "meko-optimized"`.

### 4. Compare

```
GET /api/benchmarks/comparison
```

Shows per-task token savings S and cost savings C, mean/median/spread, quality
comparison, failed runs. Confirm optimized quality is not materially worse
(baseline vs optimized quality delta ≤ 10 points).

### 5. Inspect a run

```
GET /api/experiments/{id}
GET /api/agents/{id}/usage
GET /api/metrics
```

Shows agent identities, providers, models, sessions, tokens, cost, execution
time, tool usage, context reuse rate.

### 6. Context optimizer page (frontend)

Submit a task; view retrieved memories, selected context, removed-as-redundant
context, token budget, final context package, and agent execution status.
Empty states shown when no data exists — never illustrative values.

## What to emphasize

- Real Meko integration (shared datapack, every agent uses it).
- Three independently identifiable agents, each with own run ID and usage.
- Fair matched baseline vs. optimized conditions.
- Truthful token/cost accounting (missing data = None, never fabricated).
- Quality gate: lower tokens ≠ success if quality is materially worse.
- Empty states when no data; no fabricated metrics.

## What to avoid

- Do not quote Ponytail's benchmark numbers as Macroni Pulse results.
- Do not show illustrative token savings as actual metrics.
- Do not report mock/fallback runs as live Meko experiments.
