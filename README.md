# Macroni Pulse

**Tagline:** "Do More With Fewer Tokens. Preserve Quality."

A context optimization platform that reduces redundant model context consumption in multi-agent software engineering workflows, with real Meko integration, three agent roles, a fair baseline vs. Meko-optimized benchmark, truthful token/cost accounting, quality evaluation, and a React dashboard.

## Status

Prototype under development for HackerEarth ContextCon 2027 Token Efficiency challenge.

See `docs/IMPLEMENTATION_PLAN.md` for milestones and `docs/INITIAL_AUDIT.md` for the environment audit.

## Repository structure

```
backend/      Python + FastAPI (API, agents, context, meko, optimization, experiments, accounting, evaluation, database)
frontend/     React + TypeScript + Tailwind dashboard
benchmark/    10 matched tasks, baseline & optimized runs, results
docs/         architecture, plan, Meko/Ponytail integration, benchmark methodology, security, install, submission
demo/         demo script
tests/        test suite
```

## Core principles

- **Real Meko integration only** — no substitute vector database claiming to be Meko. Graceful degradation + explicit "Meko-unavailable" flag when Meko cannot be reached.
- **Three independently identifiable agents** — Researcher/Planner, Implementer, Reviewer/Quality; each with its own run ID and usage report.
- **Fair benchmark** — ≥10 matched baseline vs. optimized pairs; same task, repo snapshot, roles, provider/model, system instructions (except context strategy).
- **Truthful accounting** — missing provider metrics represented explicitly; no fabricated token savings, quality scores, or Meko capabilities.
- **No illustrative values in the dashboard** — empty states when there is no data.

## Requirements

- Python 3.10+
- Node.js 18+ (frontend)
- Anthropic and/or OpenAI API key(s)
- Meko credentials + datapack (for live Meko runs); mock adapter used for offline tests

## Setup

```bash
# Backend
cd backend
cp ../.env.example .env   # fill in API keys and Meko settings
pip install -r requirements.txt
python -m uvicorn api.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

See `docs/INSTALLATION.md` and `docs/MEKO_INTEGRATION.md` for details.

## License

MIT
# Macroni-Pulse
