"""
R04 — MsgSend without preceding TimerTimeout in the same function scope.

MsgSend() can block indefinitely if the server crashes or becomes unresponsive.
In hard real-time code every MsgSend() should be guarded by a TimerTimeout()
call in the same function so the caller is guaranteed to unblock.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments

RULE_ID = "R04"
SEVERITY = "warning"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
    "topic/t/timertimeout.html"
)

_FUNC_START_RE = re.compile(r"^\s*\w[\w\s\*]+\s+\w+\s*\([^)]*\)\s*\{")
_MSGSEND_RE = re.compile(r"\bMsgSend(?:_r)?\s*\(")
_TIMERTIMEOUT_RE = re.compile(r"\bTimerTimeout(?:_r)?\s*\(")


def _split_into_functions(lines: list[str]) -> list[tuple[int, int]]:
    """
    Return list of (start_lineno, end_lineno) 1-based for each top-level
    function body detected.  Heuristic: a line matching _FUNC_START_RE that
    sits at column 0 or small indent, then track brace depth.
    """
    functions: list[tuple[int, int]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if _FUNC_START_RE.match(line):
            start = i
            depth = line.count("{") - line.count("}")
            j = i + 1
            while j < len(lines) and depth > 0:
                depth += lines[j].count("{")
                depth -= lines[j].count("}")
                j += 1
            functions.append((start + 1, j))  # 1-based
            i = j
        else:
            i += 1
    return functions


def check(source_code: str, filename: str = "") -> List[dict]:
    findings: List[dict] = []
    lines = strip_comments(source_code).splitlines()
    func_ranges = _split_into_functions(lines)

    for func_start, func_end in func_ranges:
        func_lines = lines[func_start - 1 : func_end]
        has_timeout = any(_TIMERTIMEOUT_RE.search(l) for l in func_lines)
        if has_timeout:
            continue
        # Flag each MsgSend in the function
        for offset, clean in enumerate(func_lines):
            m = _MSGSEND_RE.search(clean)
            if m:
                lineno = func_start + offset
                findings.append(
                    {
                        "rule_id": RULE_ID,
                        "severity": SEVERITY,
                        "line_no": lineno,
                        "col_no": m.start() + 1,
                        "message": (
                            "MsgSend() with no TimerTimeout() guard in this function — "
                            "can block indefinitely if server is unresponsive."
                        ),
                        "explanation": (
                            "Without a preceding TimerTimeout() the calling thread may "
                            "block forever when the server crashes or stalls. "
                            "Call TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND|"
                            "_NTO_TIMEOUT_REPLY, ...) before MsgSend() to bound "
                            "the blocking duration."
                        ),
                        "docs_link": DOCS_LINK,
                    }
                )
    return findings
