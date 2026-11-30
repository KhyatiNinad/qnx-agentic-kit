"""
Module M6 — QNX Process & System Introspection.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

Exports the three MCP tool handler functions:
  - qnx_pidin_parse
  - qnx_slay_check
  - qnx_hogs_top
"""

from .tools import (
    qnx_hogs_top,
    qnx_pidin_parse,
    qnx_slay_check,
)

__all__ = [
    "qnx_pidin_parse",
    "qnx_slay_check",
    "qnx_hogs_top",
]
