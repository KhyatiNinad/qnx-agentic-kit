"""Codex CLI harness adapter for QNX Agentic Kit.

Writes `.codex/config.toml` (TOML `[mcp_servers.qnx-kit]`) and `.codex/hooks.json`
using Codex's native hook schema (`SessionStart`, `PreToolUse`, `UserPromptSubmit`, `Stop`).
Codex has shell-only hooks (no granular file-edit interception), so H2 and H4 are omitted.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

MCP_SERVER_ID = "qnx-kit"

# H2 and H4 are null for Codex (see hook_map.yaml)
_HOOK_MAP: dict[str, str | None] = {
    "H1_session_start": "SessionStart",
    "H2_post_edit": None,          # not supported in Codex CLI
    "H3_pre_shell": "PreToolUse",
    "H4_mcp_guard": None,          # not supported in Codex CLI
    "H5_stop_gate": "Stop",
    "H6_rt_reminder": "UserPromptSubmit",
    "H7_secret_guard": "PreToolUse",
    "H8_autonomy_guard": "PreToolUse",
}


def _mcp_server_entry(host_os: str) -> dict:
    from harnesses._base.renderer import build_mcp_server_entry
    return build_mcp_server_entry(host_os)


def _hook_cmd(logical_id: str, host_os: str) -> str:
    from harnesses._base.renderer import build_hook_command
    return build_hook_command(logical_id, host_os)


def get_hook_config(host_os: str = "wsl") -> dict:
    """Return Codex native `.codex/hooks.json` schema."""
    events: dict[str, list[dict]] = {}
    for logical_id, codex_event in _HOOK_MAP.items():
        if codex_event is None:
            continue
        matcher = "Bash" if codex_event == "PreToolUse" else "*"
        events.setdefault(codex_event, []).append(
            {
                "matcher": matcher,
                "hooks": [
                    {
                        "type": "command",
                        "command": _hook_cmd(logical_id, host_os),
                    }
                ],
            }
        )
    return {"hooks": events}


def get_mcp_config(host_os: str = "wsl") -> dict:
    """Return MCP dictionary representation for `qak config --client codex`."""
    return {"mcpServers": {MCP_SERVER_ID: _mcp_server_entry(host_os)}}


def get_toml_config(host_os: str = "wsl") -> str:
    """Return `.codex/config.toml` content for Codex CLI."""
    from harnesses._base.renderer import render_codex_toml
    return render_codex_toml(host_os)


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Write Codex config files (`.codex/config.toml` and `.codex/hooks.json`)."""
    written: list[str] = []

    toml_path = project_dir / ".codex" / "config.toml"
    _write_text(toml_path, get_toml_config(host_os), dry_run)
    written.append(str(toml_path))

    hooks_path = project_dir / ".codex" / "hooks.json"
    _write_json(hooks_path, get_hook_config(host_os), dry_run)
    written.append(str(hooks_path))

    return written


def _write_text(path: Path, text: str, dry_run: bool) -> None:
    if dry_run:
        print(f"[dry-run] Would write: {path}")
        print(text)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"  Written: {path}")


def _write_json(path: Path, data: dict, dry_run: bool) -> None:
    _write_text(path, json.dumps(data, indent=2), dry_run)
