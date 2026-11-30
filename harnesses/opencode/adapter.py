"""OpenCode (Tier 2) harness adapter for QNX Agentic Kit.

OpenCode uses Markdown skills under `.opencode/skills/` without native hook enforcement.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

_KIT_ROOT = Path(__file__).resolve().parent.parent.parent


def install(project_dir: Path, host_os: str = "wsl", dry_run: bool = False) -> List[str]:
    """Install QNX markdown skills into `<project_dir>/.opencode/skills/`."""
    del host_os
    written: List[str] = []
    skills_src = _KIT_ROOT / "skills"
    skills_dst = Path(project_dir) / ".opencode" / "skills"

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
    return written
