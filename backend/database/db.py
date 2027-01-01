"""SQLite persistence layer.

Stores experiments, runs, agent results, and usage records so results are
inspectable after a server restart. No Redis or external infrastructure.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS experiments (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    condition TEXT NOT NULL,          -- 'baseline' | 'meko-optimized'
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'PENDING',
    created_at TEXT NOT NULL,
    started_at TEXT,
    ended_at TEXT,
    error TEXT,
    meko_available INTEGER DEFAULT 0,
    meko_adapter TEXT,
    quality_score REAL,
    tests_passed INTEGER,
    tests_failed INTEGER,
    result_json TEXT                  -- full serialized result for inspection
);

CREATE TABLE IF NOT EXISTS agent_runs (
    id TEXT PRIMARY KEY,
    experiment_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    role TEXT NOT NULL,
    status TEXT NOT NULL,
    output TEXT,
    error TEXT,
    started_at TEXT,
    ended_at TEXT,
    duration_s REAL,
    FOREIGN KEY(experiment_id) REFERENCES experiments(id)
);

CREATE TABLE IF NOT EXISTS usage_records (
    id TEXT PRIMARY KEY,
    experiment_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    model TEXT NOT NULL,
    provider TEXT NOT NULL,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cached_input_tokens INTEGER,
    total_tokens INTEGER,
    api_cost_usd REAL,
    execution_time_s REAL,
    tool_calls INTEGER DEFAULT 0,
    files_inspected INTEGER DEFAULT 0,
    files_changed INTEGER DEFAULT 0,
    code_additions INTEGER DEFAULT 0,
    code_deletions INTEGER DEFAULT 0,
    tests_passed INTEGER,
    existing_code_reused INTEGER DEFAULT 0,
    context_reuse_rate REAL,
    recorded_at TEXT NOT NULL,
    FOREIGN KEY(experiment_id) REFERENCES experiments(id)
);

CREATE INDEX IF NOT EXISTS idx_experiments_condition ON experiments(condition);
CREATE INDEX IF not exists idx_experiments_task ON experiments(task_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_experiment ON agent_runs(experiment_id);
CREATE INDEX IF NOT EXISTS idx_usage_records_experiment ON usage_records(experiment_id);
"""


class Database:
    """Thin SQLite wrapper with connection management."""

    def __init__(self, path: str | Path = "macroni_pulse.db") -> None:
        self.path = Path(path)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def init(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            conn.commit()

    def insert_experiment(self, row: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO experiments
                (id, task_id, condition, provider, model, state, created_at,
                 started_at, ended_at, error, meko_available, meko_adapter,
                 quality_score, tests_passed, tests_failed, result_json)
                VALUES (:id, :task_id, :condition, :provider, :model, :state,
                        :created_at, :started_at, :ended_at, :error,
                        :meko_available, :meko_adapter, :quality_score,
                        :tests_passed, :tests_failed, :result_json)
                """,
                row,
            )
            conn.commit()

    def update_experiment(self, experiment_id: str, **fields) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = :{k}" for k in fields)
        fields["id"] = experiment_id
        with self.connect() as conn:
            conn.execute(f"UPDATE experiments SET {cols} WHERE id = :id", fields)
            conn.commit()

    def insert_agent_run(self, row: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_runs
                (id, experiment_id, agent_id, role, status, output, error,
                 started_at, ended_at, duration_s)
                VALUES (:id, :experiment_id, :agent_id, :role, :status, :output,
                        :error, :started_at, :ended_at, :duration_s)
                """,
                row,
            )
            conn.commit()

    def insert_usage_record(self, row: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO usage_records
                (id, experiment_id, agent_id, run_id, model, provider,
                 input_tokens, output_tokens, cached_input_tokens, total_tokens,
                 api_cost_usd, execution_time_s, tool_calls, files_inspected,
                 files_changed, code_additions, code_deletions, tests_passed,
                 existing_code_reused, context_reuse_rate, recorded_at)
                VALUES (:id, :experiment_id, :agent_id, :run_id, :model, :provider,
                        :input_tokens, :output_tokens, :cached_input_tokens,
                        :total_tokens, :api_cost_usd, :execution_time_s,
                        :tool_calls, :files_inspected, :files_changed,
                        :code_additions, :code_deletions, :tests_passed,
                        :existing_code_reused, :context_reuse_rate, :recorded_at)
                """,
                row,
            )
            conn.commit()

    def get_experiment(self, experiment_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM experiments WHERE id = ?", (experiment_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_experiments(self, limit: int = 50) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM experiments ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_agent_runs(self, experiment_id: str) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_runs WHERE experiment_id = ?",
                (experiment_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_usage_records(self, experiment_id: str) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM usage_records WHERE experiment_id = ?",
                (experiment_id,),
            ).fetchall()
            return [dict(r) for r in rows]
