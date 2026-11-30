"""
Evaluation metrics for QNX-Bench.

Metrics:
  - pass@1: Fraction of tasks passing verification on first attempt
  - lint_clean_rate: Fraction of tasks with zero critical/error RT lint findings
  - evidence_completeness: Average completeness of required evidence artifacts (0.0..1.0)
  - timing_grade: Timing evidence grade (A=Hardware, B=KVM, C=QEMU/Host Sim)

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Iterable, List, Optional

GRADE_C_CAVEAT = "QEMU timing is relative only — not hardware-grade"


@dataclass
class BenchTaskResult:
    task_id: str
    condition: str
    harness: str
    passed: bool
    lint_clean: bool
    evidence_score: float
    timing_grade: str = "C"
    duration_sec: float = 0.0
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.timing_grade.upper() == "C":
            d["timing_caveat"] = GRADE_C_CAVEAT
        return d


def compute_pass_at_1(results: Iterable[BenchTaskResult]) -> float:
    """Compute pass@1 across a sequence of BenchTaskResult items."""
    items = list(results)
    if not items:
        return 0.0
    return round(sum(1 for r in items if r.passed) / len(items), 4)


def compute_lint_clean_rate(results: Iterable[BenchTaskResult]) -> float:
    """Compute fraction of tasks that are RT-lint clean."""
    items = list(results)
    if not items:
        return 0.0
    return round(sum(1 for r in items if r.lint_clean) / len(items), 4)


def compute_evidence_completeness(results: Iterable[BenchTaskResult]) -> float:
    """Compute mean evidence completeness score in [0.0, 1.0]."""
    items = list(results)
    if not items:
        return 0.0
    clamped = [max(0.0, min(1.0, float(r.evidence_score))) for r in items]
    return round(sum(clamped) / len(clamped), 4)


def normalize_timing_grade(grade: Optional[str]) -> Dict[str, Any]:
    """Normalize timing grade (A/B/C) and attach caveat for Grade C."""
    g = (grade or "C").strip().upper()
    if g not in {"A", "B", "C"}:
        g = "C"
    caveat = GRADE_C_CAVEAT if g == "C" else None
    return {
        "timing_grade": g,
        "timing_caveat": caveat,
    }


def aggregate_metrics(results: List[BenchTaskResult]) -> Dict[str, Any]:
    """Aggregate all QNX-Bench metrics over a list of task results."""
    grades = [r.timing_grade.upper() for r in results] or ["C"]
    # Conservative overall timing grade: C if any C, else B if any B, else A
    if "C" in grades:
        overall_grade = "C"
    elif "B" in grades:
        overall_grade = "B"
    else:
        overall_grade = "A"

    grade_info = normalize_timing_grade(overall_grade)
    return {
        "total_tasks": len(results),
        "passed_tasks": sum(1 for r in results if r.passed),
        "pass_at_1": compute_pass_at_1(results),
        "lint_clean_rate": compute_lint_clean_rate(results),
        "evidence_completeness": compute_evidence_completeness(results),
        "timing_grade": grade_info["timing_grade"],
        "timing_caveat": grade_info["timing_caveat"],
    }
