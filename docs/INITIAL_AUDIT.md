# Macroni Pulse — Initial Audit

**Date:** 2026-12-31  
**Author:** Claude Code (autonomous engineering agent)  
**Working directory:** `/Users/mavendrasingh/Microni Pulse` (empty, fresh git repo, `main` branch)

## 1. Repository state

The working directory `/Users/mavendrasingh/Microni Pulse` was empty — no source, no dependencies, no README, no git history. A git repository was initialized on branch `main`. There is no existing Macroni functionality to reuse.

## 2. Reference repository (Ponytail)

Path: `/Users/mavendrasingh/ponytail-1`

- **License:** MIT (copyright Dietrich Gebert). Copyright and licence notices will be preserved in `docs/PONYTAIL_INTEGRATION.md`.
- **Version:** 5.4.0 (`package.json`, `__init__.py`, `plugin.yaml` all agree).
- **Upstream:** https://github.com/DietrichGebert/ponytail
- **Core capability reused as reference:** `skills/ponytail/SKILL.md` (lazy senior dev: smallest complete change, stdlib-first, one test per non-trivial branch/loop/parser/security), the lite/full/ultra/off optimization modes, the repository-intelligence ladder (does it need to exist / already in codebase / stdlib / installed dependency / one line / minimum code), the band usage-tracking metrics (input/output/cached tokens, cost, agent time, tool calls, reuse rate), and the agentic benchmark harness (`benchmarks/agentic/run.py`, `tasks.py`, `judge.py`, `complete.py`, `compare.py`).
- **What was NOT copied:** the entire repository, its dashboard implementation, all plugins/hooks, or its published benchmark results (those remain Ponytail's, not Macroni Pulse's).

## 3. Environment

| Tool | Version |
|------|---------|
| Python | 3.14.8 |
| pip | 26.2.1 |
| Node.js | 22.19.0 |
| claude CLI | `/Users/mavendrasingh/.local/bin/claude` (installed) |

No `.env` file exists yet. No API credentials were found or assumed.

## 4. Meko

- Master-build documentation URL: https://docs.mekodata.ai
- **Meko is not indexed in Context7** (`mekodata`, `meko` searches returned unrelated libraries: Meeko/Memos/ai-memory/Basic Memory/Codebase Memory MCP — none are Meko).
- **Meko is not found in OpenRouter docs** either.
- No Meko MCP server or datapack was found in the local Claude config (`~/.claude/settings.json` has no `mcpServers`; `mcp-discover-verdicts.json` lists 4 stdio servers but none identifiable as Meko).
- **Conclusion:** Meko's actual MCP tool names, datapack schema, and auth mechanism could not be verified from available documentation. Per the master prompt ("Do not invent API endpoints or tool names"), the Macroni Pulse Meko integration is built as an **abstract adapter** (`backend/meko/`) with:
  - a real MCP-backed implementation path (to be wired to the user's Meko credentials/datapack),
  - a **mock Meko adapter** for offline tests,
  - explicit connection-validation, auth-error, timeout, bounded-retry, and graceful-degradation handling,
  - a clear marker when a run is "Meko-unavailable" (never reported as a successful Meko-enabled experiment).

The user must create a Meko datapack and configure API credentials before live Meko runs can execute (see `docs/INSTALLATION.md` and `.env.example`).

## 5. Reusable code identified

None in the target repo (it is empty). From Ponytail, the following concepts will be adapted (documented in `docs/PONYTAIL_INTEGRATION.md`):

- Minimal-change engineering (lite/full/ultra/off modes), per-experiment configurable.
- Repository intelligence: structure analysis, dependency inventory, component discovery, duplicate-code identification, convention extraction, architecture summary.
- Usage tracking: input/output/cached/total tokens, API cost, agent time, tool calls, files inspected/changed, additions/deletions, tests passed, code reused, context reuse rate.
- Benchmark harness design: isolated runs, matched conditions, `--selftest` instrument validation (good passes / bad caught), kept workspaces for offline rescoring, per-task comparison, quality gate.
- Ponytail's own benchmark numbers are **not** claimed as Macroni Pulse results.

## 6. Technical risks

| Risk | Mitigation |
|------|------------|
| Meko API unverified | Abstract adapter + mock; document exact schemas to verify against docs.mekodata.ai; graceful degradation + explicit "Meko-unavailable" flag |
| No API credentials | `.env.example` + clear install docs; all provider adapters fail loudly on missing keys (never silent) |
| Token metrics not exposed by every provider | Missing data represented explicitly as `null`/unavailable; never fabricated |
| Benchmark fairness (memory bleed between conditions) | Separate experiment configs, matched repository snapshots, same provider/model, randomized/counterbalanced run order, fresh datapack per condition |
| Frontend showing illustrative values | Empty states only; no hardcoded/fake metrics |

## 7. Deliverables to create

- `docs/INITIAL_AUDIT.md` (this file)
- `docs/IMPLEMENTATION_PLAN.md` (next)
- `backend/`, `frontend/`, `benchmark/`, `tests/`, `demo/`, `docs/`, `scripts/`
- `.env.example`, `.gitignore`, `README.md`, `LICENSE`
