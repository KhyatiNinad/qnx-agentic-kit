"""
R02 — Mutex created with PTHREAD_PRIO_NONE protocol.

PTHREAD_PRIO_NONE disables priority inheritance/ceiling on the mutex.
Any thread holding the mutex keeps its own base priority, so a high-priority
thread that blocks on the mutex experiences classic priority inversion.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments_and_strings

RULE_ID = "R02"
SEVERITY = "error"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
    "topic/p/pthread_mutexattr_setprotocol.html"
)

_PRIO_NONE_RE = re.compile(r"\bPTHREAD_PRIO_NONE\b")


def check(source_code: str, filename: str = "") -> List[dict]:
    findings: List[dict] = []
    clean_code = strip_comments_and_strings(source_code)
    for lineno, clean in enumerate(clean_code.splitlines(), start=1):
        if _PRIO_NONE_RE.search(clean):
            col = clean.index("PTHREAD_PRIO_NONE") + 1
            findings.append(
                {
                    "rule_id": RULE_ID,
                    "severity": SEVERITY,
                    "line_no": lineno,
                    "col_no": col,
                    "message": (
                        "PTHREAD_PRIO_NONE protocol on mutex disables priority "
                        "inheritance — priority inversion risk."
                    ),
                    "explanation": (
                        "With PTHREAD_PRIO_NONE, a low-priority thread holding the "
                        "mutex is not boosted when a high-priority thread blocks on it. "
                        "Use PTHREAD_PRIO_INHERIT (default) or PTHREAD_PRIO_PROTECT "
                        "to prevent unbounded priority inversion in real-time code."
                    ),
                    "docs_link": DOCS_LINK,
                }
            )
    return findings
