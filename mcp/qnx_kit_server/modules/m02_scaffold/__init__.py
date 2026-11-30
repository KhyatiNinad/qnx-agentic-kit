"""
Module M2 — QNX Project & Resource Manager Scaffolding.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

Exports the two MCP tool handler functions:
  - qnx_scaffold_project
  - qnx_scaffold_resmgr
"""

from .tools import (
    qnx_scaffold_project,
    qnx_scaffold_resmgr,
)

__all__ = [
    "qnx_scaffold_project",
    "qnx_scaffold_resmgr",
]
