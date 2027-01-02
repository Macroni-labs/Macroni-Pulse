"""Quality evaluation package.

- :class:`QualityGateResult` — outcome of the quality gate for one run.
- :func:`evaluate_task_output` — score across correctness/completeness/security/tests/code_quality.
- :func:`compare_quality` — compare baseline vs optimized; flags materially-worse quality.
- :data:`QUALITY_ACCEPTANCE_THRESHOLD` — defined before examining outcomes (0.75).

A lower-token run is NOT labelled successful if it produces materially worse
results.
"""

from .quality import (
    QualityGateResult,
    QualityDimension,
    QUALITY_ACCEPTANCE_THRESHOLD,
    compare_quality,
    evaluate_task_output,
)

__all__ = [
    "QualityGateResult",
    "QualityDimension",
    "QUALITY_ACCEPTANCE_THRESHOLD",
    "compare_quality",
    "evaluate_task_output",
]
