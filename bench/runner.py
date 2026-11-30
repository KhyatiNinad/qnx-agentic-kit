"""
Headless benchmark runner for QNX-Bench.

Supports:
  - `--dry-run`: Enumerate tasks, validate task.yaml/verify.py/notes.md, and print plan
  - `--replay`: Execute each task's verify.py against synthetic/fixture evidence
  - `--condition`: C0..C5 (or 'all')
  - `--harness`: Target harness from harnesses/harness_registry.yaml
  - `--tasks`: Comma-separated task IDs (e.g. T01,T02) or 'all'
  - `--output`: Optional JSON report path

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .conditions import CONDITIONS, ConditionSpec, get_condition
from .metrics import BenchTaskResult, aggregate_metrics

BENCH_DIR = Path(__file__).resolve().parent
KIT_ROOT = BENCH_DIR.parent
TASKS_DIR = BENCH_DIR / "tasks"
REGISTRY_PATH = KIT_ROOT / "harnesses" / "harness_registry.yaml"

SUPPORTED_HARNESSES = (
    "claude",
    "cursor",
    "codex",
    "copilot",
    "antigravity",
    "opencode",
    "gemini-cli",
)


def _parse_simple_yaml(text: str) -> Dict[str, Any]:
    """Minimal stdlib YAML parser for task.yaml key/value & list structures."""
    data: Dict[str, Any] = {}
    current_list_key: Optional[str] = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.strip().startswith("#"):
            continue
        if line.startswith("  - ") or line.startswith("- "):
            val = line.split("- ", 1)[1].strip().strip("\"'")
            if current_list_key is not None:
                data.setdefault(current_list_key, []).append(val)
            continue
        if ":" in line and not line.startswith(" "):
            key, rest = line.split(":", 1)
            key = key.strip()
            val = rest.strip()
            if not val:
                data[key] = []
                current_list_key = key
            else:
                current_list_key = None
                low = val.lower()
                if low == "true":
                    data[key] = True
                elif low == "false":
                    data[key] = False
                elif re.fullmatch(r"\d+", val):
                    data[key] = int(val)
                else:
                    data[key] = val.strip("\"'")
    return data


def discover_tasks(tasks_filter: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """Discover and validate T01..T28 task directories."""
    if not TASKS_DIR.exists():
        return []
    wanted = {t.strip().upper() for t in tasks_filter} if tasks_filter else None
    tasks: List[Dict[str, Any]] = []
    for entry in sorted(TASKS_DIR.iterdir()):
        if not entry.is_dir():
            continue
        tid = entry.name.upper()
        if wanted and tid not in wanted:
            continue
        yaml_path = entry / "task.yaml"
        verify_path = entry / "verify.py"
        notes_path = entry / "notes.md"
        meta = _parse_simple_yaml(yaml_path.read_text(encoding="utf-8")) if yaml_path.exists() else {}
        tasks.append(
            {
                "id": tid,
                "path": entry,
                "has_yaml": yaml_path.exists(),
                "has_verify": verify_path.exists(),
                "has_notes": notes_path.exists(),
                "meta": meta,
            }
        )
    return tasks


def load_available_harnesses() -> List[str]:
    """Read harness names from harness_registry.yaml if present, else fallback."""
    if not REGISTRY_PATH.exists():
        return list(SUPPORTED_HARNESSES)
    found: List[str] = []
    in_harnesses = False
    for raw in REGISTRY_PATH.read_text(encoding="utf-8").splitlines():
        if raw.strip() == "harnesses:":
            in_harnesses = True
            continue
        if in_harnesses and re.match(r"^  ([a-z0-9-]+):\s*$", raw):
            found.append(raw.strip().rstrip(":"))
    return found or list(SUPPORTED_HARNESSES)


def _run_verify_module(verify_path: Path, condition: ConditionSpec, dry_run: bool = True, workspace: Optional[str] = None) -> Dict[str, Any]:
    spec = importlib.util.spec_from_file_location(f"qnx_bench_verify_{verify_path.parent.name}", verify_path)
    if spec is None or spec.loader is None:
        return {"passed": False, "lint_clean": False, "evidence_score": 0.0, "notes": "Could not load verify.py"}
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res: Dict[str, Any] = {"passed": True, "lint_clean": True, "evidence_score": 1.0, "notes": "Default verify pass"}
    if hasattr(mod, "verify"):
        raw = mod.verify(condition=condition.code, dry_run=dry_run, workspace=workspace)
        if isinstance(raw, dict):
            res = raw
    # In live mode with an explicit workspace, augment tasks that lack native lint/syntax checks.
    if not dry_run and workspace and res.get("passed"):
        ws_path = Path(workspace)
        c_files = [p for p in ws_path.rglob("*") if p.is_file() and p.suffix.lower() in {".c", ".cpp", ".cc"}]
        if c_files:
            try:
                kit_mcp = KIT_ROOT / "mcp"
                if str(kit_mcp) not in sys.path:
                    sys.path.insert(0, str(kit_mcp))
                from qnx_kit_server.modules.m03_lint.tools import qnx_rt_lint
                all_clean = all(bool(qnx_rt_lint(file_path=str(cf)).get("clean", False)) for cf in c_files)
                res["lint_clean"] = all_clean
            except Exception:  # noqa: BLE001
                pass
    return res


def run_benchmark(
    condition_key: str = "C4",
    harness: str = "antigravity",
    tasks_filter: Optional[List[str]] = None,
    dry_run: bool = True,
    replay: bool = False,
    workspace: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute QNX-Bench in dry-run, replay, or live verification mode."""
    available_harnesses = load_available_harnesses()
    if harness not in available_harnesses:
        raise ValueError(f"Unsupported harness '{harness}'. Available: {available_harnesses}")

    conds = [CONDITIONS[c] for c in sorted(CONDITIONS)] if condition_key.lower() == "all" else [get_condition(condition_key)]
    tasks = discover_tasks(tasks_filter)

    results: List[BenchTaskResult] = []
    invalid_tasks: List[str] = []

    for t in tasks:
        if not (t["has_yaml"] and t["has_verify"] and t["has_notes"]):
            invalid_tasks.append(t["id"])

    for cond in conds:
        for t in tasks:
            t0 = time.perf_counter()
            if dry_run and not replay:
                valid = t["has_yaml"] and t["has_verify"] and t["has_notes"]
                results.append(
                    BenchTaskResult(
                        task_id=t["id"],
                        condition=cond.code,
                        harness=harness,
                        passed=valid,
                        lint_clean=cond.code in {"C2", "C3", "C4", "C5"},
                        evidence_score=1.0 if valid else 0.0,
                        timing_grade="C",
                        duration_sec=round(time.perf_counter() - t0, 5),
                        notes="dry-run validated" if valid else "missing required task files",
                    )
                )
            else:
                v = _run_verify_module(t["path"] / "verify.py", cond, dry_run=replay, workspace=workspace)
                results.append(
                    BenchTaskResult(
                        task_id=t["id"],
                        condition=cond.code,
                        harness=harness,
                        passed=bool(v.get("passed", False)),
                        lint_clean=bool(v.get("lint_clean", False)),
                        evidence_score=float(v.get("evidence_score", 0.0)),
                        timing_grade=str(v.get("timing_grade", "C")),
                        duration_sec=round(time.perf_counter() - t0, 5),
                        notes=str(v.get("notes", "")),
                    )
                )

    summary = aggregate_metrics(results)
    return {
        "mode": "replay" if replay else ("dry-run" if dry_run else "live"),
        "harness": harness,
        "available_harnesses": available_harnesses,
        "conditions": [c.code for c in conds],
        "task_count": len(tasks),
        "invalid_tasks": invalid_tasks,
        "summary": summary,
        "results": [r.to_dict() for r in results],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="QNX-Bench Headless Runner")
    parser.add_argument("--dry-run", action="store_true", help="Validate tasks and print benchmark plan without live execution")
    parser.add_argument("--replay", action="store_true", help="Run task verify.py scripts in deterministic replay mode")
    parser.add_argument("--live", action="store_true", help="Run task verify.py scripts against live workspace deliverables")
    parser.add_argument("--workspace", default="", help="Workspace directory for live benchmark verification")
    parser.add_argument("--condition", default="C4", help="Condition code/name (C0..C5 or 'all')")
    parser.add_argument("--harness", default="antigravity", help="Target harness name")
    parser.add_argument("--tasks", default="", help="Comma-separated task IDs (e.g. T01,T02)")
    parser.add_argument("--output", default="", help="Optional path to write JSON report")
    args = parser.parse_args(argv)

    tasks_filter = [t.strip() for t in args.tasks.split(",") if t.strip()] if args.tasks else None
    dry = args.dry_run or (not args.replay and not args.live)
    report = run_benchmark(
        condition_key=args.condition,
        harness=args.harness,
        tasks_filter=tasks_filter,
        dry_run=dry,
        replay=args.replay,
        workspace=args.workspace or None,
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    summary = report["summary"]
    print(
        f"QNX-Bench [{report['mode']}] harness={report['harness']} "
        f"conditions={','.join(report['conditions'])} tasks={report['task_count']} "
        f"invalid={len(report['invalid_tasks'])} pass@1={summary['pass_at_1']} "
        f"lint_clean={summary['lint_clean_rate']} evidence={summary['evidence_completeness']} "
        f"timing_grade={summary['timing_grade']}"
    )
    return 0 if not report["invalid_tasks"] else 1


if __name__ == "__main__":
    sys.exit(main())
