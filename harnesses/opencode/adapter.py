"""OpenCode (Tier 2) harness adapter for QNX Agentic Kit.

Installs QNX Markdown skills under `.opencode/skills/` and MCP server configuration
in `opencode.json` (`mcp.qnx-kit` with `type: "local"`).
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List

_KIT_ROOT = Path(__file__).resolve().parent.parent.parent
MCP_SERVER_ID = "qnx-kit"


def get_mcp_config(host_os: str = "wsl") -> Dict[str, Any]:
    """Return OpenCode `opencode.json` MCP server payload."""
    from harnesses._base.renderer import build_mcp_server_entry

    entry = build_mcp_server_entry(host_os)
    return {
        "$schema": "https://opencode.ai/config.json",
        "mcp": {
            MCP_SERVER_ID: {
                "type": "local",
                "command": [entry["command"], *entry.get("args", [])],
                "enabled": True,
                "environment": entry.get("env", {}),
            }
        },
    }


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Install QNX markdown skills into `<project_dir>/.opencode/skills/` and `opencode.json`."""
    written: List[str] = []
    project_path = Path(project_dir)
    skills_src = _KIT_ROOT / "skills"
    skills_dst = project_path / ".opencode" / "skills"

    for skill_dir in sorted(skills_src.iterdir()) if skills_src.exists() else []:
        src_md = skill_dir / "SKILL.md"
        if not src_md.is_file():
            continue
        dst_md = skills_dst / skill_dir.name / "SKILL.md"
        if dry_run:
            print(f"[dry-run] Would copy skill: {dst_md}")
        else:
            dst_md.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_md, dst_md)
        written.append(str(dst_md))

    cfg_path = project_path / "opencode.json"
    cfg = get_mcp_config(host_os)
    if not dry_run and cfg_path.exists():
        try:
            existing = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                mcp_map = existing.get("mcp", {})
                if not isinstance(mcp_map, dict):
                    mcp_map = {}
                mcp_map.update(cfg["mcp"])
                existing["$schema"] = cfg["$schema"]
                existing["mcp"] = mcp_map
                cfg = existing
        except (json.JSONDecodeError, OSError):
            pass

    if dry_run:
        print(f"[dry-run] Would write: {cfg_path}")
        print(json.dumps(cfg, indent=2))
    else:
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        print(f"  Written: {cfg_path}")
    written.append(str(cfg_path))
    return written
