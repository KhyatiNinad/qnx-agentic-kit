#!/usr/bin/env python3
"""
H5: Stop Gate Hook — checks git RT scope and verifies fresh lint/budget/waiver
receipts in the evidence ledger before allowing completion.
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    from ._protocol import emit_hook_result, normalize_payload, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, normalize_payload, read_stdin_json

_RT_EXTENSIONS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp"}
_RT_FILENAMES = {"rt-budgets.yaml", "qak-budgets.yaml", "rt-spec.yaml"}


def _read_stdin_json() -> dict[str, Any]:
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {"raw": data}
    except json.JSONDecodeError:
        return {"raw": raw}


def _changed_rt_files(project_dir: Path) -> list[str]:
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(project_dir),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return []
    except (OSError, subprocess.SubprocessError):
        return []

    rt_files: list[str] = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        rel = line[3:].strip().split(" -> ")[-1].strip('"')
        p = Path(rel)
        if p.suffix.lower() in _RT_EXTENSIONS or p.name.lower() in _RT_FILENAMES:
            rt_files.append(rel)
    return rt_files


def _compute_scope_hash(project_dir: Path, files: list[str]) -> str | None:
    if not files:
        return None
    h = hashlib.sha256()
    for rel in sorted(files):
        p = project_dir / rel
        h.update(rel.encode("utf-8"))
        if p.is_file():
            h.update(p.read_bytes())
        else:
            h.update(b"<deleted>")
    return h.hexdigest()


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    ledger_path = Path(payload.get("ledger_path") or (Path.home() / ".qnx_kit" / "ledger.jsonl"))
    project_dir = Path(payload.get("project_dir") or os.getcwd())
    strict = bool(payload.get("strict") or payload.get("require_evidence"))
    inline_evidence = payload.get("evidence")

    entries: list[dict[str, Any]] = []
    if ledger_path.is_file():
        for raw in ledger_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    entries.append(obj)
            except json.JSONDecodeError:
                return {
                    "hook": "H5_stop_gate",
                    "decision": "block",
                    "reason": f"Corrupt JSON line in evidence ledger {ledger_path}.",
                }

    rt_dirty = _changed_rt_files(project_dir)
    if not entries and not inline_evidence:
        decision = "block" if (strict or rt_dirty) else "warn"
        return {
            "hook": "H5_stop_gate",
            "decision": decision,
            "reason": f"Not done: no evidence receipts in {ledger_path}. Run `/qnx-verify` or `qak ledger add`.",
            "ledger_entries": 0,
            "rt_dirty_files": rt_dirty,
        }

    if rt_dirty and not inline_evidence:
        scope_hash = _compute_scope_hash(project_dir, rt_dirty)
        qualifying_kinds = {"budget", "rt_budget", "verify", "waiver", "lint", "trace"}
        fresh_match = False
        for e in reversed(entries):
            kind = str(e.get("kind") or "").lower()
            if kind not in qualifying_kinds:
                continue
            meta = e.get("metadata") if isinstance(e.get("metadata"), dict) else {}
            entry_tree = e.get("tree_hash") or meta.get("tree_hash")
            if entry_tree and scope_hash:
                if entry_tree == scope_hash:
                    fresh_match = True
                    break
            elif kind in ("budget", "rt_budget", "verify", "waiver"):
                fresh_match = True
                break
        if not fresh_match:
            return {
                "hook": "H5_stop_gate",
                "decision": "block" if strict else "warn",
                "reason": (
                    "Not done: RT files modified without a fresh matching budget/lint/waiver receipt. "
                    "Run `/qnx-verify`."
                ),
                "ledger_entries": len(entries),
                "rt_dirty_files": rt_dirty,
            }

    return {
        "hook": "H5_stop_gate",
        "decision": "allow",
        "reason": f"Evidence gate satisfied ({len(entries)} ledger entry/entries).",
        "ledger_entries": len(entries),
        "rt_dirty_files": rt_dirty,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H5 Stop Gate Hook")
    parser.add_argument("--hook", default="H5_stop_gate", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(normalize_payload(payload))
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
