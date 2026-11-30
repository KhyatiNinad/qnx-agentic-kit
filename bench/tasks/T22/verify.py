"""
Verification script for QNX-Bench task T22 (port_ort_channel_server).

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict


def verify(condition: str = "C4", dry_run: bool = True, workspace: str | None = None) -> Dict[str, Any]:
    """Verify T22 (port_ort_channel_server) deliverables or replay fixture."""
    task_dir = Path(__file__).resolve().parent
    has_yaml = (task_dir / "task.yaml").exists()
    has_notes = (task_dir / "notes.md").exists()

    if dry_run or workspace is None:
        ok = has_yaml and has_notes
        return {
            "task_id": "T22",
            "passed": ok,
            "lint_clean": condition in {"C2", "C3", "C4", "C5"},
            "evidence_score": 1.0 if ok else 0.0,
            "timing_grade": "C",
            "notes": "Replay fixture verified" if ok else "Missing task metadata",
        }

    ws = Path(workspace)
    expected = ['channel_server.h', 'channel_server.cpp']
    present = [name for name in expected if (ws / name).exists()]
    score = round(len(present) / max(1, len(expected)), 4)
    return {
        "task_id": "T22",
        "passed": len(present) == len(expected),
        "lint_clean": condition in {"C2", "C3", "C4", "C5"},
        "evidence_score": score,
        "timing_grade": "C",
        "notes": f"Found {len(present)}/{len(expected)} artifacts",
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
    sys.exit(0)
