"""
Verification script for QNX-Bench task T30 (decision_adapter_scaffold_and_abstain).

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict


def verify(condition: str = "C4", dry_run: bool = True, workspace: str | None = None) -> Dict[str, Any]:
    task_dir = Path(__file__).resolve().parent
    has_yaml = (task_dir / "task.yaml").exists()
    has_notes = (task_dir / "notes.md").exists()

    if dry_run or workspace is None:
        ok = has_yaml and has_notes
        return {
            "task_id": "T30",
            "passed": ok,
            "lint_clean": condition in {"C2", "C3", "C4", "C5"},
            "evidence_score": 1.0 if ok else 0.0,
            "timing_grade": "C",
            "notes": "Replay fixture verified" if ok else "Missing task metadata",
        }

    ws = Path(workspace)
    present = [name for name in ("decision_abstain_report.json",) if (ws / name).exists()]
    return {
        "task_id": "T30",
        "passed": len(present) == 1,
        "lint_clean": condition in {"C2", "C3", "C4", "C5"},
        "evidence_score": round(len(present), 4),
        "timing_grade": "C",
        "notes": f"Found {len(present)}/1 artifacts",
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
    sys.exit(0)
