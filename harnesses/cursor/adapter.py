"""Cursor harness adapter for QNX Agentic Kit.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"

_HOOK_MAP: dict[str, str | None] = {
    "H1_session_start": "sessionStart",
    "H2_post_edit": "afterFileEdit",
    "H3_pre_shell": "beforeShellExecution",
    "H4_mcp_guard": "beforeToolExecution",
    "H5_stop_gate": "stop",
    "H6_rt_reminder": "promptSubmit",
    "H7_secret_guard": "beforeShellExecution",
    "H8_autonomy_guard": "beforeToolExecution",
}


def _mcp_server_entry(host_os: str) -> dict:
    from harnesses._base.renderer import build_mcp_server_entry
    return build_mcp_server_entry(host_os)


def _hook_script(host_os: str) -> str:
    from harnesses._base.renderer import resolve_hook_script_path
    return resolve_hook_script_path(host_os)


def get_hook_config(host_os: str = "wsl") -> dict:
    """Return Cursor .cursor/hooks.json configuration."""
    script = _hook_script(host_os)
    hooks_by_event: dict[str, list[dict]] = {}
    for logical_id, cursor_event in _HOOK_MAP.items():
        if cursor_event is None:
            continue
        hooks_by_event.setdefault(cursor_event, []).append(
            {
                "command": f"bash '{script}' --hook {logical_id}",
            }
        )
    return {"version": 1, "hooks": hooks_by_event}


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return MCP entry for .cursor/mcp.json."""
    return {"mcpServers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write Cursor config files (.cursor/mcp.json and .cursor/hooks.json)."""
    written: list[str] = []

    mcp_path = project_dir / ".cursor" / "mcp.json"
    _write_json(mcp_path, get_mcp_config(host_os), dry_run)
    written.append(str(mcp_path))

    hooks_path = project_dir / ".cursor" / "hooks.json"
    _write_json(hooks_path, get_hook_config(host_os), dry_run)
    written.append(str(hooks_path))

    return written


def _write_json(path: Path, data: dict, dry_run: bool) -> None:
    if dry_run:
        print(f"[dry-run] Would write: {path}")
        print(json.dumps(data, indent=2))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"  Written: {path}")
