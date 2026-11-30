"""
R06 — Unchecked return value of MsgSend/MsgReceive/pthread_create/pthread_mutex_lock.

Ignoring return values of these calls hides failures silently.  In RT code,
an unchecked MsgSend may mask IPC failure; unchecked pthread_mutex_lock may
cause a data race; unchecked pthread_create may lose a critical thread.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments

RULE_ID = "R06"
SEVERITY = "warning"
DOCS_LINK = (
    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
    "topic/m/msgsend.html"
)

# Functions whose return values must be checked
_GUARDED_FUNCS = [
    "MsgSend",
    "MsgSend_r",
    "MsgReceive",
    "MsgReceive_r",
    "MsgReceivePulse",
    "MsgReceivePulse_r",
    "pthread_create",
    "pthread_mutex_lock",
    "pthread_mutex_trylock",
    "pthread_mutex_unlock",
]

_FUNC_CALL_RE = re.compile(
    r"\b(" + "|".join(re.escape(f) for f in _GUARDED_FUNCS) + r")\s*\(",
)

# Patterns that indicate the return value IS captured or checked
# Assignment: int rc = ..., rc = ..., if (...), (void)..., assert(...)
_CHECKED_PREFIX_RE = re.compile(
    r"""
    (?:
        \b(?:int|long|ssize_t|pid_t|int32_t|int64_t)\b.*=   # typed assignment
        | \b\w+\s*=\s*                                        # plain assignment
        | \bif\s*\(                                           # if(...)
        | \bassert\s*\(                                       # assert(...)
        | \(void\)                                            # explicit discard
        | \breturn\b                                          # return value
    )
    """,
    re.VERBOSE,
)


def check(source_code: str, filename: str = "") -> List[dict]:
    findings: List[dict] = []
    lines = strip_comments(source_code).splitlines()

    for lineno, clean in enumerate(lines, start=1):
        stripped = clean.strip()
        m = _FUNC_CALL_RE.search(clean)
        if not m:
            continue

        fn_name = m.group(1)
        # Check if the call appears to be used in an expression
        prefix = clean[: m.start()].strip()
        if _CHECKED_PREFIX_RE.search(prefix) or prefix.endswith("="):
            continue
        # Also skip if the whole line starts with a check keyword
        if _CHECKED_PREFIX_RE.match(stripped):
            continue

        findings.append(
            {
                "rule_id": RULE_ID,
                "severity": SEVERITY,
                "line_no": lineno,
                "col_no": m.start() + 1,
                "message": (
                    f"Return value of '{fn_name}()' is not checked — "
                    "silent failure possible."
                ),
                "explanation": (
                    f"{fn_name}() returns an error code that must be checked. "
                    "Ignoring it hides IPC failures, thread-creation errors, or "
                    "mutex state corruption. Assign to a variable and handle non-zero "
                    "returns with logging and appropriate recovery."
                ),
                "docs_link": DOCS_LINK,
            }
        )
    return findings
