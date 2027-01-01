"""Optimization modes (Ponytail-inspired).

Three configurable engineering modes plus an OFF mode, independently
configurable per experiment:

- LITE: complete the task, avoid unnecessary abstractions, concise report.
- FULL (default): reuse existing code, minimize changes, essential tests,
  check edge cases and security.
- ULTRA: question unnecessary requirements, deeper architecture analysis,
  identify unnecessary dependencies/complexity, detailed engineering review.
- OFF: disable optimization instructions while preserving basic safety and
  application requirements.
"""

from __future__ import annotations

from dataclasses import dataclass


class OptimizationMode(str):
    LITE = "lite"
    FULL = "full"
    ULTRA = "ultra"
    OFF = "off"

    ALL = (LITE, FULL, ULTRA, OFF)


@dataclass(frozen=True)
class OptimizationConfig:
    mode: str = OptimizationMode.FULL
    reuse_existing_code: bool = True
    minimal_change: bool = True
    add_tests: bool = True
    check_edge_cases: bool = True
    check_security: bool = True
    question_requirements: bool = False
    detailed_review: bool = False
    concise_report: bool = False


_MODE_CONFIGS: dict[str, OptimizationConfig] = {
    OptimizationMode.LITE: OptimizationConfig(
        mode=OptimizationMode.LITE,
        reuse_existing_code=True,
        minimal_change=True,
        add_tests=False,
        check_edge_cases=True,
        check_security=True,
        question_requirements=False,
        detailed_review=False,
        concise_report=True,
    ),
    OptimizationMode.FULL: OptimizationConfig(
        mode=OptimizationMode.FULL,
        reuse_existing_code=True,
        minimal_change=True,
        add_tests=True,
        check_edge_cases=True,
        check_security=True,
        question_requirements=False,
        detailed_review=False,
        concise_report=False,
    ),
    OptimizationMode.ULTRA: OptimizationConfig(
        mode=OptimizationMode.ULTRA,
        reuse_existing_code=True,
        minimal_change=False,
        add_tests=True,
        check_edge_cases=True,
        check_security=True,
        question_requirements=True,
        detailed_review=True,
        concise_report=False,
    ),
    OptimizationMode.OFF: OptimizationConfig(
        mode=OptimizationMode.OFF,
        reuse_existing_code=False,
        minimal_change=False,
        add_tests=False,
        check_edge_cases=False,
        check_security=False,
        question_requirements=False,
        detailed_review=False,
        concise_report=False,
    ),
}


def config_for_mode(mode: str) -> OptimizationConfig:
    """Return the :class:`OptimizationConfig` for a mode, defaulting to FULL."""
    mode = (mode or OptimizationMode.FULL).lower()
    if mode not in OptimizationMode.ALL:
        return _MODE_CONFIGS[OptimizationMode.FULL]
    return _MODE_CONFIGS[mode]


def is_valid_mode(mode: str) -> bool:
    return (mode or "").lower() in OptimizationMode.ALL
