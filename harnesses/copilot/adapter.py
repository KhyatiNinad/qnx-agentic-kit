"""GitHub Copilot harness adapter for QNX Agentic Kit.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"

_HOOK_MAP: dict[str, str | None] = {
    "H1_session_start": "session.start",
    "H2_post_edit": "file.edit.post",
    "H3_pre_shell": "shell.exec.pre",
    "H4_mcp_guard": "tool.invoke.pre",
    "H5_stop_gate": "session.complete",
    "H6_rt_reminder": "prompt.submit",
    "H7_secret_guard": "shell.exec.pre",
    "H8_autonomy_guard": "tool.invoke.pre",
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

_HOOK_SCRIPT = "qnx-kit-hook.sh"


def _mcp_server_entry(host_os: str) -> dict:
    from harnesses._base.renderer import build_mcp_server_entry
    return build_mcp_server_entry(host_os)


def _hook_script(host_os: str) -> str:
    from harnesses._base.renderer import resolve_hook_script_path
    return resolve_hook_script_path(host_os)


def get_hook_config(host_os: str = "wsl") -> dict:
    """Return hooks block for .github/hooks/qnx-kit.json."""
    script = _hook_script(host_os)
    hooks: list[dict] = []
    for logical_id, copilot_event in _HOOK_MAP.items():
        if copilot_event is None:
            continue
        hooks.append(
            {
                "event": copilot_event,
                "hook_id": logical_id,
                "description": _HOOK_DESCRIPTIONS.get(logical_id, ""),
                "script": script,
                "args": ["--hook", logical_id],
            }
        )
    return {"hooks": hooks}


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return MCP entry for .vscode/settings.json."""
    return {"github.copilot.mcpServers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write GitHub Copilot config files; return list of paths written."""
    written: list[str] = []

    # .vscode/settings.json (merge with existing if present)
    vscode_path = project_dir / ".vscode" / "settings.json"
    mcp_cfg = get_mcp_config(host_os)
    if not dry_run and vscode_path.exists():
        try:
            existing = json.loads(vscode_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                existing_mcp = existing.get("github.copilot.mcpServers", {})
                if not isinstance(existing_mcp, dict):
                    existing_mcp = {}
                existing_mcp.update(mcp_cfg["github.copilot.mcpServers"])
                existing["github.copilot.mcpServers"] = existing_mcp
                mcp_cfg = existing
        except (json.JSONDecodeError, OSError):
            pass
    _write_json(vscode_path, mcp_cfg, dry_run)
    written.append(str(vscode_path))

    # .github/hooks/qnx-kit.json
    hooks_path = project_dir / ".github" / "hooks" / "qnx-kit.json"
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
