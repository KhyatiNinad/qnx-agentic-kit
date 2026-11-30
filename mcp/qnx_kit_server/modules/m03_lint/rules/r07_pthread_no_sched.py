"""
R07 — pthread_create without pthread_attr_setschedpolicy in same function scope.

Creating a thread without explicitly setting its scheduling policy means it
inherits the creator's policy (usually SCHED_OTHER), which provides no
real-time guarantees.  RT threads must have SCHED_FIFO or SCHED_RR set
explicitly via pthread_attr_setschedpolicy before pthread_create.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments

RULE_ID = "R07"
SEVERITY = "warning"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
    "topic/p/pthread_attr_setschedpolicy.html"
)

_CREATE_RE = re.compile(r"\bpthread_create\s*\(")
_SCHEDPOL_RE = re.compile(r"\bpthread_attr_setschedpolicy\s*\(")

_FUNC_START_RE = re.compile(r"^\w[\w\s\*]+\s+\w+\s*\([^)]*\)\s*\{")


def _function_ranges(lines: list[str]) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    i = 0
    while i < len(lines):
        if _FUNC_START_RE.match(lines[i]):
            depth = lines[i].count("{") - lines[i].count("}")
            start = i
            j = i + 1
            while j < len(lines) and depth > 0:
                depth += lines[j].count("{")
                depth -= lines[j].count("}")
                j += 1
            ranges.append((start + 1, j))
            i = j
        else:
            i += 1
    return ranges


def check(source_code: str, filename: str = "") -> List[dict]:
    findings: List[dict] = []
    lines = strip_comments(source_code).splitlines()
    func_ranges = _function_ranges(lines)

    for func_start, func_end in func_ranges:
        func_lines = lines[func_start - 1 : func_end]
        has_sched = any(_SCHEDPOL_RE.search(l) for l in func_lines)
        if has_sched:
            continue
        for offset, clean in enumerate(func_lines):
            m = _CREATE_RE.search(clean)
            if m:
                findings.append(
                    {
                        "rule_id": RULE_ID,
                        "severity": SEVERITY,
                        "line_no": func_start + offset,
                        "col_no": m.start() + 1,
                        "message": (
                            "pthread_create() without pthread_attr_setschedpolicy() "
                            "— thread may not get real-time scheduling."
                        ),
                        "explanation": (
                            "Without pthread_attr_setschedpolicy(SCHED_FIFO) the new "
                            "thread inherits the creator's scheduling class. "
                            "Explicitly set SCHED_FIFO + priority with "
                            "pthread_attr_setschedpolicy() and "
                            "pthread_attr_setschedparam() before pthread_create()."
                        ),
                        "docs_link": DOCS_LINK,
                    }
                )
    return findings
