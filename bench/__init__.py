"""
QNX-Bench — Evaluation & Ablation Harness for qnx-agentic-kit.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from .conditions import CONDITIONS, ConditionSpec, get_condition, list_conditions
from .metrics import (
    BenchTaskResult,
    aggregate_metrics,
    compute_evidence_completeness,
    compute_lint_clean_rate,
    compute_pass_at_1,
    normalize_timing_grade,
)

__all__ = [
    "CONDITIONS",
    "ConditionSpec",
    "get_condition",
    "list_conditions",
    "BenchTaskResult",
    "compute_pass_at_1",
    "compute_lint_clean_rate",
    "compute_evidence_completeness",
    "normalize_timing_grade",
    "aggregate_metrics",
]
