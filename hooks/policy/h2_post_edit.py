#!/usr/bin/env python3
"""
H2: Post-Edit Hook — runs M3 RT LintEngine on modified C/C++ source files.
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

try:
    from ._protocol import emit_hook_result, normalize_payload, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, normalize_payload, read_stdin_json

_C_EXTENSIONS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp"}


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


def _load_lint_engine():
    try:
        from qnx_kit_server.modules.m03_lint.engine import LintEngine
        return LintEngine()
    except ImportError:
        # Resolve relative to qnx-agentic-kit/hooks/policy/ -> ../../mcp
        mcp_dir = Path(__file__).resolve().parents[2] / "mcp"
        if mcp_dir.is_dir() and str(mcp_dir) not in sys.path:
            sys.path.insert(0, str(mcp_dir))
        try:
            from qnx_kit_server.modules.m03_lint.engine import LintEngine
            return LintEngine()
        except ImportError:
            return None


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    payload = normalize_payload(payload)
    file_path = str(payload.get("file_path") or payload.get("path") or "")
    content = payload.get("content")

    if file_path and Path(file_path).suffix.lower() not in _C_EXTENSIONS:
        return {
            "hook": "H2_post_edit",
            "decision": "allow",
            "reason": f"Skipped non-C/C++ file: {file_path}",
        }

    if content is None and file_path:
        p = Path(file_path)
        if not p.is_file():
            return {
                "hook": "H2_post_edit",
                "decision": "allow",
                "reason": f"File not found on disk for lint: {file_path}",
            }
        content = p.read_text(encoding="utf-8", errors="replace")

    if not content:
        return {
            "hook": "H2_post_edit",
            "decision": "allow",
            "reason": "No source content provided to lint.",
        }

    engine = _load_lint_engine()
    if engine is None:
        return {
            "hook": "H2_post_edit",
            "decision": "warn",
            "reason": "M3 LintEngine unavailable; skipped RT lint check.",
        }

    findings = engine.run(str(content), filename=file_path)
    active = [f for f in findings if not getattr(f, "suppressed", False)]
    if not active:
        return {
            "hook": "H2_post_edit",
            "decision": "allow",
            "reason": f"RT lint clean ({len(findings)} suppressed).",
            "finding_count": 0,
        }

    errors = [f for f in active if getattr(f, "severity", "") == "error"]
    summary = [
        {"rule_id": f.rule_id, "severity": f.severity, "line_no": f.line_no, "message": f.message}
        for f in active[:10]
    ]
    decision = "block" if errors and payload.get("strict") else "warn"
    return {
        "hook": "H2_post_edit",
        "decision": decision,
        "reason": f"RT lint found {len(active)} active issue(s) ({len(errors)} error(s)) in {file_path or '<stdin>'}.",
        "finding_count": len(active),
        "findings": summary,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H2 Post-Edit RT Lint Hook")
    parser.add_argument("--hook", default="H2_post_edit", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(payload)
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
