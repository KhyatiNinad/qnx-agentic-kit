"""Gemini CLI (Tier 2) harness adapter for QNX Agentic Kit.

Writes MCP server configuration into `<project_dir>/.gemini/gemini_mcp.json`.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"


def get_mcp_config(host_os: str = "wsl") -> dict:
    from harnesses._base.renderer import build_mcp_server_entry
    return {"mcpServers": {MCP_SERVER_ID: build_mcp_server_entry(host_os)}}


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    mcp_path = Path(project_dir) / ".gemini" / "gemini_mcp.json"
    data = get_mcp_config(host_os)
    if dry_run:
        print(f"[dry-run] Would write: {mcp_path}")
        print(json.dumps(data, indent=2))
    else:
        mcp_path.parent.mkdir(parents=True, exist_ok=True)
        mcp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return [str(mcp_path)]
