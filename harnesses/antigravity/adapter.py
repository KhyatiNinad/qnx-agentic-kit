"""Antigravity (AGY) harness adapter for QNX Agentic Kit.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"

_HOOK_MAP: dict[str, str] = {
    "H1_session_start": "on_session_start",
    "H2_post_edit": "on_file_edit",
    "H3_pre_shell": "on_shell_command",
    "H4_mcp_guard": "on_tool_call",
    "H5_stop_gate": "on_task_complete",
    "H6_rt_reminder": "on_user_message",
    "H7_secret_guard": "on_all_io",
    "H8_autonomy_guard": "on_tool_call",
}

_HOOK_DESCRIPTIONS: dict[str, str] = {
    "H1_session_start": "Doctor check + env-state injection",
    "H2_post_edit": "RT lint on changed files",
    "H3_pre_shell": "Block dangerous/non-allowlisted commands",
    "H4_mcp_guard": "Guard MCP deploy/verify invocations",
    "H5_stop_gate": "Reject done if RT evidence missing",
    "H6_rt_reminder": "RT keyword detection + evidence discipline",
    "H7_secret_guard": "Redact credentials from commands/outputs",
    "H8_autonomy_guard": "Enforce autonomy level L0-L3",
}


def _mcp_server_entry(host_os: str) -> dict:
    from harnesses._base.renderer import build_mcp_server_entry
    return build_mcp_server_entry(host_os)


def _hook_script(host_os: str) -> str:
    from harnesses._base.renderer import resolve_hook_script_path
    return resolve_hook_script_path(host_os)


def get_plugin_manifest(host_os: str = "wsl") -> dict:
    """Return AGY plugin manifest with valid skills[], hooks[], mcp_servers[]."""
    script = _hook_script(host_os)
    hooks = [
        {
            "event": agy_event,
            "hook_id": logical_id,
            "description": _HOOK_DESCRIPTIONS.get(logical_id, ""),
            "command": f"bash '{script}' --hook {logical_id}",
        }
        for logical_id, agy_event in _HOOK_MAP.items()
    ]
    return {
        "plugin_id": "qnx-agentic-kit",
        "name": "QNX Agentic Kit",
        "version": "0.1.0",
        "description": "MCP + hooks for QNX 8.0 real-time development via qnx-kit",
        "skills": [
            {"name": "qnx-journey", "path": "skills/qnx-journey/SKILL.md"},
            {"name": "qnx-getting-started", "path": "skills/qnx-getting-started/SKILL.md"},
            {"name": "qnx-realtime-design", "path": "skills/qnx-realtime-design/SKILL.md"},
            {"name": "qnx-trace-analysis", "path": "skills/qnx-trace-analysis/SKILL.md"},
        ],
        "hooks": hooks,
        "mcp_servers": {MCP_SERVER_ID: _mcp_server_entry(host_os)},
    }


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return AGY-style MCP servers block."""
    return {"servers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def install(project_dir: Path | None = None, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write AGY plugin files under project_dir/.gemini/qnx-agentic-kit (or ~/.gemini/...)."""
    written: list[str] = []
    base_dir = (
        Path(project_dir) / ".gemini" / "config" / "plugins" / "qnx-agentic-kit"
        if project_dir is not None
        else Path.home() / ".gemini" / "config" / "plugins" / "qnx-agentic-kit"
    )

    manifest_path = base_dir / "plugin.json"
    _write_json(manifest_path, get_plugin_manifest(host_os), dry_run)
    written.append(str(manifest_path))

    mcp_path = base_dir / "mcp_servers.json"
    _write_json(mcp_path, get_mcp_config(host_os), dry_run)
    written.append(str(mcp_path))

    return written


def _write_json(path: Path, data: dict, dry_run: bool) -> None:
    if dry_run:
        print(f"[dry-run] Would write: {path}")
        print(json.dumps(data, indent=2))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"  Written: {path}")
