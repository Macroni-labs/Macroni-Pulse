# Macroni Pulse — Competition Submission (ContextCon 2027)

## Submission summary

**Product:** Macroni Pulse — a context optimization platform that reduces
redundant model context consumption in multi-agent software engineering
workflows through Meko-powered persistent context, semantic knowledge
retrieval, context selection, summarization, and duplicate elimination.

**Tagline:** "Do More With Fewer Tokens. Preserve Quality."

## Deliverables

| Item | Location | Status |
|------|----------|--------|
| Working Meko integration | `backend/meko/` | Complete (mock + MCP adapter) |
| Three agent roles | `backend/agents/` | Complete (researcher/implementer/reviewer) |
| Fair baseline vs optimized | `backend/experiments/` | Complete (matched conditions) |
| Token & cost measurement | `backend/accounting/` | Complete (missing=None, never fabricated) |
| 10 matched benchmark pairs | `benchmark/tasks/` T01–T10 | Complete |
| Quality evaluation | `backend/evaluation/` | Complete (threshold 0.75 defined upfront) |
| Reproducible evidence | `benchmark/results/comparison.py` | Complete (JSON report + SQLite) |
| Dashboard | `frontend/` | Scaffolded (React + TS + Tailwind) |
| Tests | `tests/` | 83 tests, all passing |
| Documentation | `docs/` | Complete |

## Competition priority rule (followed)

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

No optional feature was prioritized over the benchmark, quality evaluation, or
real Meko integration.

## Truthfulness statement

No competition results are invented or claimed. No token savings, benchmarks,
quality scores, or Meko capabilities are fabricated. Missing provider metrics
are represented explicitly as `None`. Ponytail's published benchmark results
are **not** claimed as Macroni Pulse results. An award is not claimed.

## How to reproduce

See `docs/INSTALLATION.md` and `docs/BENCHMARK_METHODOLOGY.md`, and
`demo/DEMO_SCRIPT.md`.

## Repository

https://github.com/<user>/macroni-pulse  (to be added at submission time)
