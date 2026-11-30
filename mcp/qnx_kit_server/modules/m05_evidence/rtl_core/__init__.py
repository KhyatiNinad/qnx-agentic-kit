"""
RTL Core — Real-Time Evidence analysis primitives for Module M5.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from .analyses import SUPPORTED_ANALYSES, run_analysis
from .budgets import check_budgets, parse_budgets_yaml
from .ingest import build_task_profiles, build_trace_summary, parse_trace
from .model import TaskProfile, TraceEvent, TraceSummary
from .reports import generate_html_report, generate_svg_histogram
from .schedulability import check_rta
from .statistics import bootstrap_ci, compare_samples, mann_whitney_u

__all__ = [
    "SUPPORTED_ANALYSES",
    "TaskProfile",
    "TraceEvent",
    "TraceSummary",
    "bootstrap_ci",
    "build_task_profiles",
    "build_trace_summary",
    "check_budgets",
    "check_rta",
    "compare_samples",
    "generate_html_report",
    "generate_svg_histogram",
    "mann_whitney_u",
    "parse_budgets_yaml",
    "parse_trace",
    "run_analysis",
]
