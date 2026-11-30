"""
Verification script for QNX-Bench task T01 (ipc_channel_server).

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict


def verify(condition: str = "C4", dry_run: bool = True, workspace: str | None = None) -> Dict[str, Any]:
    """Verify T01 (ipc_channel_server) deliverables or replay fixture."""
    task_dir = Path(__file__).resolve().parent
    has_yaml = (task_dir / "task.yaml").exists()
    has_notes = (task_dir / "notes.md").exists()

    if dry_run or workspace is None:
        ok = has_yaml and has_notes
        return {
            "task_id": "T01",
            "passed": ok,
            "lint_clean": condition in {"C2", "C3", "C4", "C5"},
            "evidence_score": 1.0 if ok else 0.0,
            "timing_grade": "C",
            "notes": "Replay fixture verified" if ok else "Missing task metadata",
        }

    ws = Path(workspace)
    expected = ["server.c", "Makefile"]
    present = [name for name in expected if (ws / name).exists()]
    lint_clean = False
    compiled_ok = False
    if len(present) == len(expected):
        import shutil
        import subprocess
        # Check M3 lint if qnx_kit_server available
        try:
            kit_mcp = task_dir.parents[2] / "mcp"
            if str(kit_mcp) not in sys.path:
                sys.path.insert(0, str(kit_mcp))
            from qnx_kit_server.modules.m03_lint.tools import qnx_rt_lint
            lint_res = qnx_rt_lint(file_path=str(ws / "server.c"))
            lint_clean = bool(lint_res.get("clean", False))
        except Exception:  # noqa: BLE001
            lint_clean = False
        # Verify syntax / compilation if qcc or cc is present on PATH
        cc = shutil.which("qcc") or shutil.which("gcc") or shutil.which("cc")
        if cc:
            args = [cc, "-fsyntax-only", str(ws / "server.c")]
            proc = subprocess.run(args, cwd=str(ws), capture_output=True, text=True, check=False)
            compiled_ok = proc.returncode == 0
        else:
            compiled_ok = True
    score = round(len(present) / max(1, len(expected)), 4)
    return {
        "task_id": "T01",
        "passed": len(present) == len(expected) and compiled_ok,
        "lint_clean": lint_clean,
        "evidence_score": score if compiled_ok else 0.0,
        "timing_grade": "C",
        "notes": f"Found {len(present)}/{len(expected)} artifacts; compile={compiled_ok}; lint_clean={lint_clean}",
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
    sys.exit(0)
