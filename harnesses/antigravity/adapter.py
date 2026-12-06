"""Antigravity (AGY) harness adapter for QNX Agentic Kit.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"
_KIT_ROOT = Path(__file__).resolve().parent.parent.parent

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
    """Return clean Antigravity plugin.json metadata (bundles use separate files)."""
    return {
        "name": "qnx-agentic-kit",
        "displayName": "QNX Agentic Kit",
        "version": "0.2.0",
        "description": "53-tool QNX 8.0 MCP server, 14 domain skills, 8 policy hooks, and 4 specialist agents.",
        "license": "Apache-2.0",
        "keywords": ["qnx", "rtos", "realtime", "embedded", "mcp", "qemu"],
    }


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return Antigravity plugin mcp_config.json using the `mcpServers` key."""
    return {"mcpServers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def get_hooks_config(host_os: str = "wsl") -> dict:
    """Return Antigravity plugin hooks.json payload."""
    script = _hook_script(host_os)
    return {
        "hooks": [
            {
                "event": agy_event,
                "hook_id": logical_id,
                "description": _HOOK_DESCRIPTIONS.get(logical_id, ""),
                "command": f"bash '{script}' --hook {logical_id}",
            }
            for logical_id, agy_event in _HOOK_MAP.items()
        ]
    }


def _copy_dir(src: Path, dst: Path, dry_run: bool) -> None:
    if not src.exists():
        return
    if dry_run:
        print(f"[dry-run] Would sync directory: {src} -> {dst}")
        return
    shutil.copytree(src, dst, dirs_exist_ok=True)


def install(project_dir: Path | None = None, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write Antigravity plugin bundle under .agents/plugins/qnx-agentic-kit (or ~/.gemini/config/plugins/...)."""
    written: list[str] = []
    base_dir = (
        Path(project_dir) / ".agents" / "plugins" / "qnx-agentic-kit"
        if project_dir is not None
        else Path.home() / ".gemini" / "config" / "plugins" / "qnx-agentic-kit"
    )

    manifest_path = base_dir / "plugin.json"
    _write_json(manifest_path, get_plugin_manifest(host_os), dry_run)
    written.append(str(manifest_path))

    mcp_path = base_dir / "mcp_config.json"
    _write_json(mcp_path, get_mcp_config(host_os), dry_run)
    written.append(str(mcp_path))

    hooks_path = base_dir / "hooks.json"
    _write_json(hooks_path, get_hooks_config(host_os), dry_run)
    written.append(str(hooks_path))

    _copy_dir(_KIT_ROOT / "skills", base_dir / "skills", dry_run)
    _copy_dir(_KIT_ROOT / "agents", base_dir / "agents", dry_run)

    agents_md = _KIT_ROOT / "AGENTS.md"
    if agents_md.exists():
        rules_md = base_dir / "rules" / "AGENTS.md"
        if dry_run:
            print(f"[dry-run] Would copy: {agents_md} -> {rules_md}")
        else:
            rules_md.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(agents_md, rules_md)
            written.append(str(rules_md))

    return written


def _write_json(path: Path, data: dict, dry_run: bool) -> None:
    if dry_run:
        print(f"[dry-run] Would write: {path}")
        print(json.dumps(data, indent=2))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"  Written: {path}")
