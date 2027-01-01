"""Experiments package: experiment execution engine and state machine.

- :class:`ExperimentState` — PENDING / RUNNING / COMPLETED / FAILED / CANCELLED.
- :class:`Experiment` — one task x one condition run with full telemetry.
- :class:`ExperimentEngine` — runs experiments through the three-agent orchestrator,
  persists to SQLite, never blocks the API event loop.
"""

from .engine import Experiment, ExperimentEngine, ExperimentState

__all__ = ["Experiment", "ExperimentEngine", "ExperimentState"]
