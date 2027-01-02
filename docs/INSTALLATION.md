# Macroni Pulse — Installation

## Prerequisites

- Python 3.10+ (tested with 3.14.8)
- Node.js 18+ (frontend)
- pip / venv

## 1. Clone and create the environment

```bash
cd /path/to/macroni-pulse
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

## 2. Configure environment

```bash
cp .env.example .env
# Edit .env and fill in at least one provider API key:
#   ANTHROPIC_API_KEY=sk-...
#   OPENAI_API_KEY=sk-...
#
# For live Meko runs (optional; offline tests use the mock adapter):
#   MEKO_ENABLED=true
#   MEKO_URL=https://your-meko-instance/mcp
#   MEKO_API_KEY=...
#   MEKO_DATAPACK_ID=macroni-pulse-demo
```

Meko credentials are **not required** for offline tests; the mock adapter is
used by default (`MEKO_ENABLED=false`).

## 3. Run the backend

```bash
cd backend
python -m uvicorn api.main:app --reload
```

The API is available at `http://localhost:8000`; `GET /api/health` confirms
it is up; `GET /api/meko/health` reports Meko status.

## 4. Run the frontend

```bash
cd frontend
npm install
npm run dev   # or npm run build for production
```

The dashboard connects to the backend API.

## 5. Run the tests

```bash
# from repo root
source .venv/bin/activate
pip install pytest pytest-asyncio
python -m pytest
```

All tests are offline (no provider SDK, no network, no API keys required).

## 6. Live Meko runs (optional)

Before live Meko runs, verify Meko's actual MCP tool names against
https://docs.mekodata.ai and update `backend/meko/mcp_adapter.py` (the tool
names there are placeholders pending verification). Then set
`MEKO_ENABLED=true`, `MEKO_URL`, and `MEKO_API_KEY` in `.env`.

Any run executed through the mock adapter or fallback is marked
`meko_available=False` and is never reported as a successful Meko-enabled
experiment.

## 7. Reproduce the benchmark

The benchmark engine runs matched T01–T10 baseline vs. Meko-optimized pairs
through the three-agent orchestrator and writes a JSON report. See
`docs/BENCHMARK_METHODOLOGY.md` and `demo/DEMO_SCRIPT.md`.
