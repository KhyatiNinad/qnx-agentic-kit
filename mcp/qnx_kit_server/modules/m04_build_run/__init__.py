"""
Module M4 — QNX Build & Run.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

Exports the seven MCP tool handler functions for target lifecycle,
building, deploying/running, crash retrieval, and log fetching.
"""

from .tools import (
    qnx_build,
    qnx_deploy_run,
    qnx_get_crash,
    qnx_logs,
    qnx_target_down,
    qnx_target_status,
    qnx_target_up,
)

__all__ = [
    "qnx_target_up",
    "qnx_target_down",
    "qnx_target_status",
    "qnx_build",
    "qnx_deploy_run",
    "qnx_get_crash",
    "qnx_logs",
]
