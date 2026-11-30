"""
R01 — Channel created with _NTO_CHF_FIXED_PRIORITY flag.

Using _NTO_CHF_FIXED_PRIORITY disables priority inheritance on the channel,
meaning a low-priority server will not inherit the priority of a high-priority
client, causing unbounded priority inversion.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import List

from ._utils import strip_comments_and_strings

RULE_ID = "R01"
SEVERITY = "error"
DOCS_LINK = "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/channelcreate.html"

# Match ChannelCreate or ChannelCreate_r calls that include the flag
_FLAG_RE = re.compile(
    r"\bChannelCreate(?:_r)?\s*\([^)]*\b_NTO_CHF_FIXED_PRIORITY\b[^)]*\)",
    re.DOTALL,
)

# Also match macro/constant assignment patterns:
#   flags = _NTO_CHF_FIXED_PRIORITY | ...
#   int flags = _NTO_CHF_FIXED_PRIORITY
_ASSIGN_RE = re.compile(
    r"\b_NTO_CHF_FIXED_PRIORITY\b",
)


def check(source_code: str, filename: str = "") -> List[dict]:
    """Return findings for R01."""
    findings: List[dict] = []
    clean_code = strip_comments_and_strings(source_code)

    for lineno, clean in enumerate(clean_code.splitlines(), start=1):
        if _ASSIGN_RE.search(clean):
            col = clean.index("_NTO_CHF_FIXED_PRIORITY") + 1
            findings.append(
                {
                    "rule_id": RULE_ID,
                    "severity": SEVERITY,
                    "line_no": lineno,
                    "col_no": col,
                    "message": (
                        "_NTO_CHF_FIXED_PRIORITY disables priority inheritance "
                        "on this channel — potential unbounded priority inversion."
                    ),
                    "explanation": (
                        "When _NTO_CHF_FIXED_PRIORITY is set, MsgSend() callers do NOT "
                        "donate their priority to the receiving thread. A high-priority "
                        "client can be blocked indefinitely by a low-priority server. "
                        "Remove this flag to enable priority inheritance, or document "
                        "the deliberate design choice with a risk-acceptance comment."
                    ),
                    "docs_link": DOCS_LINK,
                }
            )

    return findings
