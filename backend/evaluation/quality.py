"""Quality evaluation: quality gate for experiment outputs.

Compares baseline vs optimized runs across:
- functional test results
- requirement completeness
- correctness
- security
- code quality
- regression tests

A lower-token run must NOT be labelled successful if it produces materially
worse results. The quality acceptance threshold is defined before examining
benchmark outcomes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class QualityDimension:
    """A single quality dimension result."""

    name: str
    score: float  # 0.0 - 1.0
    passed: bool
    details: str = ""
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass
class QualityGateResult:
    """Outcome of the quality gate for one experiment run."""

    task_id: str
    condition: str  # "baseline" | "meko-optimized"
    overall_score: float  # 0.0 - 1.0
    passed: bool
    threshold: float
    dimensions: list[QualityDimension] = field(default_factory=list)
    token_savings_vs_baseline: float | None = None
    quality_acceptable: bool = True  # False = lower tokens but materially worse

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "condition": self.condition,
            "overall_score": self.overall_score,
            "passed": self.passed,
            "threshold": self.threshold,
            "dimensions": [
                {
                    "name": d.name,
                    "score": d.score,
                    "passed": d.passed,
                    "details": d.details,
                    "evidence": d.evidence,
                }
                for d in self.dimensions
            ],
            "token_savings_vs_baseline": self.token_savings_vs_baseline,
            "quality_acceptable": self.quality_acceptable,
        }


# Quality acceptance threshold: defined BEFORE examining benchmark outcomes.
# A run is acceptable only if its overall score meets this threshold.
QUALITY_ACCEPTANCE_THRESHOLD = 0.75


def evaluate_task_output(
    *,
    task_id: str,
    condition: str,
    output: str,
    tests_passed: int | None = None,
    tests_total: int | None = None,
    quality_criteria: list[str] | None = None,
    security_concerns: list[str] | None = None,
    reference_output: str | None = None,
    threshold: float = QUALITY_ACCEPTANCE_THRESHOLD,
) -> QualityGateResult:
    """Evaluate one task output against quality dimensions.

    This is the quality gate. Dimensions:

    - correctness: does the output do what the task asks (vs reference/output)
    - completeness: requirement coverage vs quality_criteria
    - security: absence of security concerns
    - tests: functional test pass rate
    - code_quality: heuristic structure check (no obvious bloat/breakage)

    A run passes only if overall_score >= threshold AND quality_acceptable.
    """
    security_concerns = security_concerns or []
    quality_criteria = quality_criteria or []

    # ---- correctness: compare against reference if available ----
    if reference_output is not None:
        correct = _similarity(output, reference_output)
    else:
        correct = 1.0 if output and len(output.strip()) > 10 else 0.5

    # ---- completeness: how many quality criteria are addressed ----
    if quality_criteria:
        addressed = sum(
            1 for c in quality_criteria if _criterion_addressed(c, output)
        )
        completeness = addressed / len(quality_criteria)
    else:
        completeness = 0.8  # neutral when no criteria given

    # ---- security: penalize concerns ----
    security = max(0.0, 1.0 - 0.5 * len(security_concerns))

    # ---- tests: functional pass rate ----
    if tests_total and tests_total > 0:
        tests_score = tests_passed / tests_total
    elif tests_passed is not None:
        tests_score = 1.0 if tests_passed > 0 else 0.0
    else:
        tests_score = 0.6  # neutral

    # ---- code quality: heuristic on output length/structure ----
    code_quality = _code_quality_score(output)

    dimensions = [
        QualityDimension("correctness", round(correct, 3), correct >= 0.6,
                         "output matches task intent" if correct >= 0.6 else "output may not address task"),
        QualityDimension("completeness", round(completeness, 3), completeness >= 0.6,
                         f"{sum(1 for c in quality_criteria if _criterion_addressed(c, output))}/{len(quality_criteria)} criteria addressed"
                         if quality_criteria else "no criteria provided"),
        QualityDimension("security", round(security, 3), security >= 0.75,
                         "no security concerns" if not security_concerns
                         else f"{len(security_concerns)} concern(s)"),
        QualityDimension("tests", round(tests_score, 3), tests_score >= 0.6,
                         f"{tests_passed}/{tests_total} tests passed"
                         if tests_total else "no test data"),
        QualityDimension("code_quality", round(code_quality, 3), code_quality >= 0.5,
                         "acceptable structure" if code_quality >= 0.5 else "structure concerns"),
    ]

    overall = round(sum(d.score for d in dimensions) / len(dimensions), 3)
    passed = overall >= threshold
    quality_acceptable = passed  # lower tokens do not excuse worse quality

    return QualityGateResult(
        task_id=task_id,
        condition=condition,
        overall_score=overall,
        passed=passed,
        threshold=threshold,
        dimensions=dimensions,
        quality_acceptable=quality_acceptable,
    )


def compare_quality(
    baseline: QualityGateResult,
    optimized: QualityGateResult,
) -> dict[str, Any]:
    """Compare baseline vs optimized quality results.

    Returns a dict indicating whether the optimized run is materially worse
    (which would disqualify it even if it saves tokens).
    """
    delta = optimized.overall_score - baseline.overall_score
    materially_worse = delta < -0.10  # more than 10 points worse
    return {
        "baseline_score": baseline.overall_score,
        "optimized_score": optimized.overall_score,
        "delta": round(delta, 3),
        "baseline_passed": baseline.passed,
        "optimized_passed": optimized.passed,
        "materially_worse": materially_worse,
        "optimized_acceptable": optimized.quality_acceptable,
        "verdict": (
            "optimized quality acceptable"
            if optimized.quality_acceptable and not materially_worse
            else "optimized quality NOT acceptable - do not claim token savings as a win"
        ),
    }


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def _similarity(a: str, b: str) -> float:
    """Simple token-overlap similarity (0-1)."""
    if not a or not b:
        return 0.0
    aw = set(a.lower().split())
    bw = set(b.lower().split())
    if not aw or not bw:
        return 0.0
    return len(aw & bw) / len(aw | bw)


def _criterion_addressed(criterion: str, output: str) -> bool:
    """Heuristic: does the output appear to address this criterion?"""
    cw = set(criterion.lower().split())
    ow = set(output.lower().split())
    # Addressed if at least half the criterion's meaningful words appear.
    meaningful = {w for w in cw if len(w) > 3}
    if not meaningful:
        return True
    return len(meaningful & ow) >= max(1, len(meaningful) // 2)


def _code_quality_score(output: str) -> float:
    """Heuristic code quality: penalizes very long/empty outputs, rewards structure."""
    if not output:
        return 0.0
    length = len(output)
    if length < 20:
        return 0.3
    if length > 5000:
        return 0.6  # possibly bloated
    # Reward presence of structure markers.
    markers = 0
    for m in ("def ", "class ", "function", "return", "import", "test", "assert"):
        if m in output:
            markers += 1
    return min(1.0, 0.5 + markers * 0.08)
