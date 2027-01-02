# Macroni Pulse — Meko Integration

## Overview

Meko is the primary shared context and persistent-memory layer for Macroni
Pulse. Every agent uses the **same project datapack** so knowledge, decisions,
and token usage are shared across agent sessions and experiment runs.

## Integration abstraction

`backend/meko/` provides a pluggable port (`MekoAdapter`) with two
implementations:

| Adapter | Use | File |
|---------|-----|------|
| `McpMekoAdapter` | Live Meko MCP server | `backend/meko/mcp_adapter.py` |
| `MockMekoAdapter` | Offline tests / fallback | `backend/meko/mock_adapter.py` |

The factory (`backend/meko/factory.py`) selects the adapter from environment
variables:

- `MEKO_ENABLED=false` (default) → mock adapter (offline tests)
- `MEKO_ENABLED=true` + `MEKO_URL` + `MEKO_API_KEY` → real MCP adapter
- `MEKO_ENABLED=true` without URL/key → raises `MekoNotConfiguredError` loudly
  (never silently substitutes mock)

## Required Meko workflows

Each maps to a port method:

1. Search project context → `search_context(query, task_category, top_k)`
2. Retrieve relevant memories → `retrieve_memories(agent_id, task_id, top_k)`
3. Add verified knowledge → `add_knowledge(content, source, tags, verified)`
4. Retrieve project documentation → `retrieve_documentation(topic, top_k)`
5. Share knowledge across sessions → `share_knowledge(content, source, target_sessions)`
6. Record conversations/artifacts → `record_conversation(run_id, agent_id, messages)`
7. Retrieve decision traces → `retrieve_decision_traces(run_id, agent_id, top_k)`
8. Record token usage → `record_token_usage(usage)`

## Error handling

- `MekoNotConfiguredError` — no credentials
- `MekoAuthenticationError` — bad credentials (401/403)
- `MekoConnectionError` — unreachable
- `MekoTimeoutError` — timeout
- `MekoOperationError` — business-logic error
- `MekoUnavailableError` — caller requires a live result but Meko is down

Bounded retries (3 attempts), per-call timeouts (30s), clear logs. Nothing is
silently swallowed as success.

## Fallback / graceful degradation

When Meko is unreachable, `validate_connection()` returns `reachable=False` and
callers degrade to a fallback context package marked `meko_available=False`.
Such runs are **never** reported as successful Meko-enabled experiments.

## Mock adapter (offline tests)

Fully programmable in-memory adapter. Can be configured to fail specific
methods a bounded number of times, then succeed — used to verify that failures
are never silent. Tests assert call history via `adapter.calls`.

## Important: Meko schema verification

Meko (https://docs.mekodata.ai) is **not indexed** in any documentation source
available to this build (Context7, OpenRouter docs return unrelated libraries).
The MCP tool names in `backend/meko/mcp_adapter.py` (e.g.
`meko_search_context`, `meko_retrieve_memories`, …) are **placeholders** that
MUST be verified against docs.mekodata.ai before live Meko runs are trusted.
Do not treat them as the real Meko API.

## One shared datapack

Default datapack id: `macroni-pulse-demo` (overridable via `MEKO_DATAPACK_ID`).
Every agent (researcher, implementer, reviewer) uses the same adapter instance
and therefore the same datapack.

## Local operational database

SQLite (`backend/database/`) stores experiment metadata, run identifiers, and
UI preferences. It does **not** silently replace Meko's shared-memory
responsibilities; Meko remains the context/memory layer.
