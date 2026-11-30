"""
Shared text-processing helpers for M3 RT lint rules.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re

# Matches C/C++ string literals, line comments, or block comments.
# Preserves string literals intact (so rules can still inspect them if needed)
# while replacing comment characters (except newlines) with spaces so that
# line_no and col_no remain exact.
_COMMENT_OR_STR_RE = re.compile(
    r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')|(//[^\n]*|/\*[\s\S]*?\*/)'
)


def strip_comments(source_code: str) -> str:
    """Return *source_code* with ``//`` and ``/* ... */`` comments blanked out.

    Newlines inside block comments are preserved so line numbers and column
    offsets remain identical to the original source.
    """

    def _repl(match: re.Match[str]) -> str:
        if match.group(1) is not None:
            return match.group(1)
        comment = match.group(2)
        return "".join("\n" if ch == "\n" else " " for ch in comment)

    return _COMMENT_OR_STR_RE.sub(_repl, source_code)


def strip_comments_and_strings(source_code: str) -> str:
    """Return *source_code* with comments and string/char literal interiors blanked out."""

    def _repl(match: re.Match[str]) -> str:
        text = match.group(1) if match.group(1) is not None else match.group(2)
        return "".join("\n" if ch == "\n" else " " for ch in text)

    return _COMMENT_OR_STR_RE.sub(_repl, source_code)
