"""
R03 — Dynamic memory allocation (malloc/new/free) in hot path.

Dynamic allocation inside tight loops or annotated hot-paths causes
non-deterministic latency due to heap fragmentation and OS-level page faults.
Real-time threads must pre-allocate all needed memory before entering
periodic/event-driven loops.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments_and_strings

RULE_ID = "R03"
SEVERITY = "warning"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.user_guide/"
    "topic/memory_management.html"
)

# Allocation calls
_ALLOC_RE = re.compile(
    r"\b(malloc|calloc|realloc|free|new|delete)\s*[\(\[]",
)

# Hot-path loop openers
_HOT_LOOP_RE = re.compile(
    r"\b(while\s*\(\s*1\s*\)|for\s*\(\s*;\s*;\s*\))",
)

# Explicit annotation
_HOT_ANNOTATION_RE = re.compile(r"//\s*rt:hot\b")


def _find_block_end(lines: list[str], start: int) -> int:
    """Return 0-based line index of the closing '}' matching the '{' on/after start."""
    depth = 0
    opened = False
    for i in range(start, len(lines)):
        opens = lines[i].count("{")
        closes = lines[i].count("}")
        if opens > 0:
            opened = True
        depth += opens - closes
        if opened and depth <= 0:
            return i
    return len(lines) - 1


def check(source_code: str, filename: str = "") -> List[dict]:
    findings: List[dict] = []
    raw_lines = source_code.splitlines()
    lines = strip_comments_and_strings(source_code).splitlines()

    # Collect hot regions as sets of line numbers (1-based)
    hot_lines: set[int] = set()

    # 1. Lines annotated with // rt:hot (the NEXT line is hot)
    for idx, line in enumerate(raw_lines):
        if _HOT_ANNOTATION_RE.search(line):
            hot_lines.add(idx + 2)  # 1-based next line

    # 2. Lines inside while(1) or for(;;) blocks (including single-line while(1) { ... })
    for idx, clean in enumerate(lines):
        if _HOT_LOOP_RE.search(clean):
            end_idx = _find_block_end(lines, idx)
            for ln in range(idx, end_idx + 1):
                hot_lines.add(ln + 1)  # +1 for 1-based

    # Flag alloc calls in hot regions
    for lineno, clean in enumerate(lines, start=1):
        if lineno not in hot_lines:
            continue
        m = _ALLOC_RE.search(clean)
        if m:
            findings.append(
                {
                    "rule_id": RULE_ID,
                    "severity": SEVERITY,
                    "line_no": lineno,
                    "col_no": m.start() + 1,
                    "message": (
                        f"Dynamic allocation '{m.group(1)}' in hot path — "
                        "non-deterministic latency risk."
                    ),
                    "explanation": (
                        "malloc/free/new/delete inside tight loops or rt:hot regions "
                        "can cause page faults and heap-lock contention, breaking "
                        "real-time guarantees. Pre-allocate all buffers before entering "
                        "the periodic loop, or use a lock-free pool allocator."
                    ),
                    "docs_link": DOCS_LINK,
                }
            )
    return findings
