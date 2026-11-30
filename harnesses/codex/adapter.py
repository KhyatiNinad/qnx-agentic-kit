"""Codex CLI harness adapter for QNX Agentic Kit.

Codex has shell-only hooks (no granular file-edit interception).
H2 (post_edit) and H4 (mcp_guard) are intentionally omitted — not supported.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"

# H2 and H4 are null for Codex (see hook_map.yaml)
_HOOK_MAP: dict[str, str | None] = {
    "H1_session_start": "session_start",
    "H2_post_edit": None,          # not supported in Codex CLI
    "H3_pre_shell": "before_shell",
    "H4_mcp_guard": None,          # not supported in Codex CLI
    "H5_stop_gate": "on_stop",
    "H6_rt_reminder": "prompt_input",
    "H7_secret_guard": "before_shell",
    "H8_autonomy_guard": "before_shell",
}

_HOOK_DESCRIPTIONS: dict[str, str] = {
    "H1_session_start": "Doctor check + env-state injection",
    "H3_pre_shell": "Block dangerous/non-allowlisted commands",
    "H5_stop_gate": "Reject done if RT evidence missing",
    "H6_rt_reminder": "RT keyword detection + evidence discipline",
    "H7_secret_guard": "Redact credentials from commands/outputs",
    "H8_autonomy_guard": "Enforce autonomy level L0-L3",
}

_HOOK_SCRIPT = "qnx-kit-hook.sh"


def _mcp_server_entry(host_os: str) -> dict:
    from harnesses._base.renderer import build_mcp_server_entry
    return build_mcp_server_entry(host_os)


def _hook_script(host_os: str) -> str:
    from harnesses._base.renderer import resolve_hook_script_path
    return resolve_hook_script_path(host_os)


def get_hook_config(host_os: str = "wsl") -> dict:
    """Return hooks block for .codex/hooks.json (shell-only hooks)."""
    script = _hook_script(host_os)
    hooks: list[dict] = []
    for logical_id, codex_event in _HOOK_MAP.items():
        if codex_event is None:
            continue
        hooks.append(
            {
                "event": codex_event,
                "hook_id": logical_id,
                "description": _HOOK_DESCRIPTIONS.get(logical_id, ""),
                "script": script,
                "args": ["--hook", logical_id],
            }
        )
    return {"hooks": hooks}


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return MCP entry for .codex/mcp.json."""
    return {"mcpServers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write Codex config files; return list of paths written."""
    written: list[str] = []

    # .codex/mcp.json
    mcp_path = project_dir / ".codex" / "mcp.json"
    _write_json(mcp_path, get_mcp_config(host_os), dry_run)
    written.append(str(mcp_path))

    # .codex/hooks.json
    hooks_path = project_dir / ".codex" / "hooks.json"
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
