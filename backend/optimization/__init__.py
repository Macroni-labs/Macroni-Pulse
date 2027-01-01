"""Optimization modes package (Ponytail-inspired lite/full/ultra/off)."""

from .modes import (
    OptimizationConfig,
    OptimizationMode,
    config_for_mode,
    is_valid_mode,
)

__all__ = ["OptimizationConfig", "OptimizationMode", "config_for_mode", "is_valid_mode"]
