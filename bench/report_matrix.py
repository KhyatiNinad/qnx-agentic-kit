"""
Multi-harness QNX-Bench campaign runner & publication report generator.
Runs C0..C5 or single condition across all registered harnesses (`claude`, `cursor`,
`codex`, `copilot`, `antigravity`, `opencode`, `gemini-cli`) in `--replay` or `--dry-run`.

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

KIT_ROOT = Path(__file__).resolve().parent.parent
if str(KIT_ROOT) not in sys.path:
    sys.path.insert(0, str(KIT_ROOT))

from bench.runner import SUPPORTED_HARNESSES, run_benchmark


def run_matrix(
    condition_key: str = "C4",
    replay: bool = True,
    tasks_filter: List[str] | None = None,
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    for harness in SUPPORTED_HARNESSES:
        rep = run_benchmark(
            condition_key=condition_key,
            harness=harness,
            tasks_filter=tasks_filter,
            dry_run=not replay,
            replay=replay,
        )
        rows.append({
            "harness": harness,
            "mode": rep["mode"],
            "condition": condition_key,
            "tasks": rep["task_count"],
            "pass_at_1": rep["summary"]["pass_at_1"],
            "lint_clean_rate": rep["summary"]["lint_clean_rate"],
            "evidence_rate": rep["summary"]["evidence_completeness"],
            "timing_grade": rep["summary"]["timing_grade"],
        })
    return {
        "status": "ok",
        "condition": condition_key,
        "harnesses_tested": len(rows),
        "matrix": rows,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate QNX-Bench multi-harness matrix report")
    parser.add_argument("--condition", default="C4")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)

    result = run_matrix(condition_key=args.condition, replay=not args.dry_run)
    if args.output:
        Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"QNX-Bench Matrix condition={result['condition']} harnesses={result['harnesses_tested']}")
    for r in result["matrix"]:
        print(
            f"  harness={r['harness']:12s} tasks={r['tasks']} "
            f"pass@1={r['pass_at_1']:.2f} lint_clean={r['lint_clean_rate']:.2f} "
            f"evidence={r['evidence_rate']:.2f} grade={r['timing_grade']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
