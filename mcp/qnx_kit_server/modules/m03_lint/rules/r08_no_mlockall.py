"""
R08 — Real-time thread pattern detected but mlockall() not called in file.

Without mlockall(MCL_CURRENT | MCL_FUTURE) the process's memory pages may be
paged out to swap.  The first access after a page-out causes a hard page fault
with milliseconds of latency — catastrophic for hard real-time threads.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments

RULE_ID = "R08"
SEVERITY = "warning"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
    "topic/m/mlockall.html"
)

# Patterns that indicate this file defines/uses real-time threads
_RT_PATTERNS = [
    re.compile(r"\bSCHED_FIFO\b"),
    re.compile(r"\bSCHED_RR\b"),
    re.compile(r"\bpthread_attr_setschedpolicy\b"),
    re.compile(r"\bTimerCreate\b"),
    re.compile(r"\btimer_create\b"),
]

_MLOCKALL_RE = re.compile(r"\bmlockall\s*\(")


def check(source_code: str, filename: str = "") -> List[dict]:
    clean_code = strip_comments(source_code)
    # Check if file has RT indicators
    has_rt = any(p.search(clean_code) for p in _RT_PATTERNS)
    if not has_rt:
        return []

    # Check if mlockall is called anywhere in file
    if _MLOCKALL_RE.search(clean_code):
        return []

    # Find the first RT indicator line to report against
    lines = clean_code.splitlines()
    report_line = 1
    for idx, line in enumerate(lines, start=1):
        for p in _RT_PATTERNS:
            if p.search(line):
                report_line = idx
                break
        else:
            continue
        break

    return [
        {
            "rule_id": RULE_ID,
            "severity": SEVERITY,
            "line_no": report_line,
            "col_no": 1,
            "message": (
                "Real-time thread usage detected but mlockall() not found — "
                "page faults may cause unbounded latency spikes."
            ),
            "explanation": (
                "mlockall(MCL_CURRENT | MCL_FUTURE) must be called (typically in "
                "main() before spawning RT threads) to pin all process pages in RAM. "
                "Without it, demand paging can introduce millisecond-scale latency "
                "on first access after a page-out, violating hard RT deadlines."
            ),
            "docs_link": DOCS_LINK,
        }
    ]
