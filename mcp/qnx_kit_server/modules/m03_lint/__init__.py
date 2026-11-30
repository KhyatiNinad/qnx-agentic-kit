"""
Module M3: Real-Time Lint Engine for QNX 8.0 C/C++ code.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from .engine import LintEngine, LintFinding
from .tools import qnx_rt_lint, qnx_rt_lint_explain

__all__ = [
    "LintEngine",
    "LintFinding",
    "qnx_rt_lint",
    "qnx_rt_lint_explain",
]
