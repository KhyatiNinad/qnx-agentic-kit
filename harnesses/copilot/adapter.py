"""GitHub Copilot (VS Code Agent & Copilot CLI) harness adapter for QNX Agentic Kit.

Writes `.vscode/mcp.json` (`servers.qnx-kit`) for VS Code Copilot Agent Mode
and `.github/hooks/hooks.json` for Copilot policy hooks (H1-H8).
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"

_HOOK_MAP: dict[str, str | None] = {
    "H1_session_start": "sessionStart",
    "H2_post_edit": "postToolUse",
    "H3_pre_shell": "preToolUse",
    "H4_mcp_guard": "preToolUse",
    "H5_stop_gate": "stop",
    "H6_rt_reminder": "userPromptSubmitted",
    "H7_secret_guard": "preToolUse",
    "H8_autonomy_guard": "preToolUse",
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
    entry = build_mcp_server_entry(host_os)
    return {"type": "stdio", **entry}


def _hook_cmd(logical_id: str, host_os: str) -> str:
    from harnesses._base.renderer import build_hook_command
    return build_hook_command(logical_id, host_os)


def get_hook_config(host_os: str = "wsl") -> dict:
    """Return hooks block for .github/hooks/hooks.json."""
    hooks_by_event: dict[str, list[dict]] = {}
    for logical_id, copilot_event in _HOOK_MAP.items():
        if copilot_event is None:
            continue
        cmd = _hook_cmd(logical_id, host_os)
        entry = {
            "type": "command",
            "bash": cmd if host_os != "windows" else _hook_cmd(logical_id, "linux"),
            "powershell": cmd if host_os == "windows" else _hook_cmd(logical_id, "wsl"),
            "comment": _HOOK_DESCRIPTIONS.get(logical_id, ""),
        }
        hooks_by_event.setdefault(copilot_event, []).append(entry)
    return {"version": 1, "hooks": hooks_by_event}


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return MCP entry for .vscode/mcp.json."""
    return {"servers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write GitHub Copilot config files (`.vscode/mcp.json` and `.github/hooks/hooks.json`)."""
    written: list[str] = []

    mcp_path = project_dir / ".vscode" / "mcp.json"
    mcp_cfg = get_mcp_config(host_os)
    if not dry_run and mcp_path.exists():
        try:
            existing = json.loads(mcp_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                existing_servers = existing.get("servers", {})
                if not isinstance(existing_servers, dict):
                    existing_servers = {}
                existing_servers.update(mcp_cfg["servers"])
                existing["servers"] = existing_servers
                mcp_cfg = existing
        except (json.JSONDecodeError, OSError):
            pass
    _write_json(mcp_path, mcp_cfg, dry_run)
    written.append(str(mcp_path))

    hooks_path = project_dir / ".github" / "hooks" / "hooks.json"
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
