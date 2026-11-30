"""Claude Code harness adapter for QNX Agentic Kit.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

_HOOK_MAP: dict[str, str | None] = {
    "H1_session_start": "SessionStart",
    "H2_post_edit": "PostToolUse",
    "H3_pre_shell": "PreToolUse",
    "H4_mcp_guard": "PreToolUse",
    "H5_stop_gate": "Stop",
    "H6_rt_reminder": "UserPromptSubmit",
    "H7_secret_guard": "PreToolUse",
    "H8_autonomy_guard": "PreToolUse",
}

MCP_SERVER_ID = "qnx-kit"


def _mcp_server_entry(host_os: str) -> dict:
    from harnesses._base.renderer import build_mcp_server_entry
    return build_mcp_server_entry(host_os)


def _hook_script_cmd(logical_id: str, host_os: str) -> str:
    from harnesses._base.renderer import resolve_hook_script_path
    script = resolve_hook_script_path(host_os)
    return f"bash '{script}' --hook {logical_id}"


def get_hook_config(host_os: str = "wsl") -> dict:
    """Return Claude Code native .claude/settings.json hooks schema."""
    events: dict[str, list[dict]] = {}
    for logical_id, claude_event in _HOOK_MAP.items():
        if claude_event is None:
            continue
        entry = {
            "matcher": "*",
            "hooks": [
                {
                    "type": "command",
                    "command": _hook_script_cmd(logical_id, host_os),
                }
            ],
        }
        events.setdefault(claude_event, []).append(entry)
    return {"hooks": events}


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return MCP entry for claude_desktop_config.json."""
    return {"mcpServers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write Claude config files; return list of paths written (or would-write if dry_run)."""
    written: list[str] = []

    settings_path = project_dir / ".claude" / "settings.json"
    _write_json(settings_path, get_hook_config(host_os), dry_run)
    written.append(str(settings_path))

    mcp_path = project_dir / "claude_desktop_config.json"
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
