"""Configuration and hook renderer across agent harnesses."""

import json
from pathlib import Path
from typing import Dict, Any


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
        kit_dir = str(Path(__file__).resolve().parents[2].resolve())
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
            "github.copilot.mcpServers": {
                "qnx-kit": server_entry
            }
        }

    return {"qnx-kit": server_entry}
