# Macroni Pulse — Security

## Secrets handling

- API keys (Anthropic, OpenAI) and Meko credentials are read exclusively from
  environment variables (`.env`, not committed).
- `.env` is gitignored; `.env.example` is provided with placeholder values.
- API keys never enter frontend bundles, server logs, or Git history.
- Sensitive config (e.g. webhook tokens) must never be written to settings
  files or the repo (cf. Ponytail's keychain guidance).

## Provider adapters

- Anthropic and OpenAI adapters raise `ProviderNotConfiguredError` when the
  SDK or API key is missing — they never return fake usage.
- Missing provider metrics are represented explicitly as `None`; nothing is
  fabricated.

## Meko integration

- Authentication errors surfaced as `MekoAuthenticationError` (401/403).
- Connection failures as `MekoConnectionError`; timeouts as
  `MekoTimeoutError`.
- Bounded retries, per-call timeouts; no silent failure swallowing.
- Mock adapter for offline tests never pretends a failed operation succeeded.

## Context optimization

- Deduplication preserves source references; important constraints are never
  removed solely because they appear multiple times.
- Summarization preserves requirements, constraints, security rules,
  interfaces, dependencies, file references, and known limitations.
- Token budget validation never truncates blindly; when the budget cannot
  preserve all important information, it reports the limitation and
  prioritizes correctness.

## Experiment execution

- Long-running jobs run as background asyncio tasks; API event loop never
  blocked.
- Job states: PENDING → RUNNING → COMPLETED | FAILED | CANCELLED.
- Results persisted to SQLite; inspectable after restart.
- No automatic PR merging; destructive Git operations and external publishing
  require user approval.

## Infrastructure

- SQLite for local prototype state; no Redis, Kubernetes, or unnecessary
  infrastructure.
- Input validation at trust boundaries; error handling that prevents data loss.

## Threat model & limitations

- This is a prototype for a hackathon, not a production security boundary.
- Provider API keys on the host are trusted to the operator.
- Meko credential handling depends on the operator configuring `MEKO_API_KEY`
  safely (keychain or env, never committed).
