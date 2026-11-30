"""
R05 — sleep/usleep/nanosleep used for periodic timing.

Delay-based loops (sleep/usleep/nanosleep) drift over time because they
measure elapsed time from wakeup, not an absolute clock edge.  Periodic
real-time tasks must use a timer-and-pulse pattern (timer_create + MsgReceive
pulse) to maintain deterministic period.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments

RULE_ID = "R05"
SEVERITY = "warning"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
    "topic/t/timer_create.html"
)

# Match sleep/usleep/nanosleep calls
_SLEEP_RE = re.compile(r"\b(sleep|usleep|nanosleep)\s*\(")

# Context: inside a loop suggests periodic use
_LOOP_RE = re.compile(r"\b(while|for)\s*\(")


def check(source_code: str, filename: str = "") -> List[dict]:
    findings: List[dict] = []
    lines = strip_comments(source_code).splitlines()

    # Determine which lines are inside loops (simple heuristic: scan for
    # enclosing while/for before the sleep call within the same function)
    # For simplicity: flag ALL sleep calls — in RT code there's essentially
    # no valid use of sleep for timing. The rule is intentionally broad.

    for lineno, clean in enumerate(lines, start=1):
        m = _SLEEP_RE.search(clean)
        if m:
            fn = m.group(1)
            findings.append(
                {
                    "rule_id": RULE_ID,
                    "severity": SEVERITY,
                    "line_no": lineno,
                    "col_no": m.start() + 1,
                    "message": (
                        f"'{fn}()' used for periodic timing — "
                        "drifts over time; use timer_create + pulse instead."
                    ),
                    "explanation": (
                        f"{fn}() measures delay from wakeup, not from an absolute "
                        "clock edge, so each iteration accumulates jitter. "
                        "Create a CLOCK_MONOTONIC interval timer with timer_create(), "
                        "configure it to send a pulse, and block on MsgReceive() to "
                        "achieve drift-free periodic activation."
                    ),
                    "docs_link": DOCS_LINK,
                }
            )
    return findings
