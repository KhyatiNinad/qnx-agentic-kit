"""
R09 — printf/fprintf/slog2f in hot path (blocking I/O, variable latency).

stdio and slog2 calls involve system calls, possible mutex locks, and
non-deterministic kernel scheduling.  Inside tight loops or rt:hot regions
they introduce variable latency that breaks real-time deadlines.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments

RULE_ID = "R09"
SEVERITY = "warning"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.user_guide/"
    "topic/debugging.html"
)

_IO_RE = re.compile(r"\b(printf|fprintf|sprintf|snprintf|slog2f|slogf)\s*\(")
_HOT_LOOP_RE = re.compile(r"\b(while\s*\(\s*1\s*\)|for\s*\(\s*;\s*;\s*\))")
_HOT_ANNOTATION_RE = re.compile(r"//\s*rt:hot\b")


def _find_block_end(lines: list[str], start: int) -> int:
    depth = 0
    for i in range(start, len(lines)):
        depth += lines[i].count("{")
        depth -= lines[i].count("}")
        if depth <= 0 and i > start:
            return i
    return len(lines) - 1


def check(source_code: str, filename: str = "") -> List[dict]:
    findings: List[dict] = []
    raw_lines = source_code.splitlines()
    lines = strip_comments(source_code).splitlines()

    hot_lines: set[int] = set()

    for idx, line in enumerate(raw_lines):
        if _HOT_ANNOTATION_RE.search(line):
            hot_lines.add(idx + 2)  # next line (1-based)

    for idx, clean in enumerate(lines):
        if _HOT_LOOP_RE.search(clean):
            end_idx = _find_block_end(lines, idx)
            for ln in range(idx + 1, end_idx + 1):
                hot_lines.add(ln + 1)  # 1-based

    for lineno, clean in enumerate(lines, start=1):
        if lineno not in hot_lines:
            continue
        m = _IO_RE.search(clean)
        if m:
            fn = m.group(1)
            findings.append(
                {
                    "rule_id": RULE_ID,
                    "severity": SEVERITY,
                    "line_no": lineno,
                    "col_no": m.start() + 1,
                    "message": (
                        f"'{fn}()' in hot path — blocking I/O with variable latency."
                    ),
                    "explanation": (
                        f"{fn}() involves a stdio/slog mutex and a write() syscall. "
                        "In a tight loop or rt:hot region this introduces jitter of "
                        "10–100 µs per call. Use a lock-free ring-buffer logger and "
                        "drain it from a low-priority background thread instead."
                    ),
                    "docs_link": DOCS_LINK,
                }
            )
    return findings
