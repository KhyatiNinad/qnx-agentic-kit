"""
Module M7 — QNX Porting Audit & Patch Verification.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

Exports the two MCP tool handler functions:
  - qnx_port_audit
  - qnx_port_patch_check
"""

from .tools import (
    qnx_port_audit,
    qnx_port_patch_check,
)

__all__ = [
    "qnx_port_audit",
    "qnx_port_patch_check",
]
