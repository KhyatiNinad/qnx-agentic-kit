"""Configuration and hook renderer across agent harnesses."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

_HOOK_POLICY_FILES: Dict[str, str] = {
    "H1_session_start": "h1_session_start.py",
    "H2_post_edit": "h2_post_edit.py",
    "H3_pre_shell": "h3_pre_shell.py",
    "H4_mcp_guard": "h4_mcp_guard.py",
    "H5_stop_gate": "h5_stop_gate.py",
    "H6_rt_reminder": "h6_rt_reminder.py",
    "H7_secret_guard": "h7_secret_guard.py",
    "H8_autonomy_guard": "h8_autonomy_guard.py",
}


def _to_wsl_path(path: Path) -> str:
    """Convert a Windows Path (or POSIX Path) to a WSL /mnt/<drive>/... path."""
    s = str(path.resolve())
    if len(s) >= 2 and s[1] == ":":
        drive = s[0].lower()
        rest = s[2:].replace("\\", "/")
        return f"/mnt/{drive}{rest}"
    return s.replace("\\", "/")


def resolve_hook_script_path(host_os: str = "wsl") -> str:
    """Return the host-appropriate absolute path to hooks/qnx-kit-hook.sh."""
    hook_path = Path(__file__).resolve().parents[2] / "hooks" / "qnx-kit-hook.sh"
    if host_os == "wsl":
        return _to_wsl_path(hook_path)
    return str(hook_path.resolve())


def build_hook_command(logical_id: str, host_os: str = "wsl") -> str:
    """Return an executable hook command string for the target host OS."""
    if host_os == "wsl":
        script = resolve_hook_script_path("wsl")
        return (
            f"wsl.exe -d Ubuntu-24.04 -- bash -lc "
            f"\"source ~/qnx800/qnxsdp-env.sh >/dev/null 2>&1 || true; '{script}' --hook {logical_id}\""
        )
    if host_os == "windows":
        policy_file = _HOOK_POLICY_FILES.get(logical_id)
        if policy_file:
            py_script = (Path(__file__).resolve().parents[2] / "hooks" / "policy" / policy_file).resolve()
            return f'python "{py_script}" --hook {logical_id}'
    script = resolve_hook_script_path(host_os)
    return f"bash '{script}' --hook {logical_id}"


def build_mcp_server_entry(host_os: str = "wsl") -> Dict[str, Any]:
    """Build the canonical `qnx-kit` MCP server entry for a target host OS."""
    if host_os == "wsl":
        kit_dir = _to_wsl_path(Path(__file__).resolve().parents[2])
        command = "wsl.exe"
        args = [
            "-d",
            "Ubuntu-24.04",
            "--",
            "bash",
            "-lc",
            f"source ~/qnx800/qnxsdp-env.sh >/dev/null 2>&1 || true; cd '{kit_dir}' && PYTHONPATH='{kit_dir}/mcp' python3 -m qnx_kit_server.server",
        ]
    else:
        command = "python3" if host_os in ("linux", "mac") else "python"
        args = ["-m", "qnx_kit_server.server"]

    return {
        "command": command,
        "args": args,
        "env": {
            "QNX_KIT_LOG_LEVEL": "INFO",
            **({} if host_os == "wsl" else {"PYTHONPATH": str((Path(__file__).resolve().parents[2] / "mcp").resolve())}),
        },
    }


def _toml_str(value: str) -> str:
    return json.dumps(value)


def render_codex_toml(host_os: str = "wsl") -> str:
    """Render `.codex/config.toml` with `[mcp_servers.qnx-kit]`."""
    entry = build_mcp_server_entry(host_os=host_os)
    args_toml = ", ".join(_toml_str(a) for a in entry["args"])
    lines = [
        "[mcp_servers.qnx-kit]",
        f"command = {_toml_str(entry['command'])}",
        f"args = [{args_toml}]",
        "startup_timeout_sec = 30",
    ]
    env = entry.get("env") or {}
    if env:
        lines.append("")
        lines.append("[mcp_servers.qnx-kit.env]")
        for k, v in env.items():
            lines.append(f"{k} = {_toml_str(str(v))}")
    return "\n".join(lines) + "\n"


def render_mcp_config(harness_name: str, host_os: str = "wsl") -> Dict[str, Any]:
    """Generate the MCP configuration dictionary for a given harness."""
    server_entry = build_mcp_server_entry(host_os=host_os)

    if harness_name in ["claude", "cursor", "codex", "gemini-cli"]:
        return {
            "mcpServers": {
                "qnx-kit": server_entry
            }
        }
    elif harness_name == "antigravity":
        return {
            "servers": {
                "qnx-kit": server_entry
            }
        }
    elif harness_name == "copilot":
        return {
            "servers": {
                "qnx-kit": {
                    "type": "stdio",
                    **server_entry,
                }
            }
        }

    return {"qnx-kit": server_entry}
