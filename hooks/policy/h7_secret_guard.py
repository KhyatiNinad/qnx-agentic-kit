#!/usr/bin/env python3
"""
H7: Secret Guard Hook — recursively detects and redacts credentials, PEM keys,
and URL passwords across nested tool payloads.
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

try:
    from ._protocol import emit_hook_result, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, read_stdin_json

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), "[REDACTED:PRIVATE_KEY]"),
    (re.compile(r"(https?://)([^:\s/@]+):([^@\s/]+)@"), r"\1[REDACTED]:[REDACTED]@"),
    (re.compile(r"\b((?:API_KEY|APIKEY|TOKEN|AUTH_TOKEN|ACCESS_TOKEN|PASSWORD|PASSWD|SECRET|SECRET_KEY|PRIVATE_KEY)\s*[:=]\s*)(['\"]?)([^\s'\",;}{]+)\2", re.IGNORECASE), r"\1\2[REDACTED]\2"),
    (re.compile(r"\b(Bearer\s+)([A-Za-z0-9._\-+/=]{12,})", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"\b(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"), r"[REDACTED]"),
]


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


def _redact_text(text: str) -> tuple[str, int]:
    hits = 0
    redacted = text
    for pattern, repl in _SECRET_PATTERNS:
        redacted, count = pattern.subn(repl, redacted)
        hits += count
    return redacted, hits


def _scan_recursive(obj: Any, path: str, out_fields: dict[str, str]) -> int:
    hits_total = 0
    if isinstance(obj, str):
        if obj:
            red, hits = _redact_text(obj)
            if hits > 0:
                hits_total += hits
                out_fields[path] = red
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sub_path = f"{path}.{k}" if path else str(k)
            hits_total += _scan_recursive(v, sub_path, out_fields)
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            hits_total += _scan_recursive(v, f"{path}[{idx}]", out_fields)
    return hits_total


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    redacted_fields: dict[str, str] = {}
    total_hits = _scan_recursive(payload, "", redacted_fields)

    if total_hits == 0:
        return {
            "hook": "H7_secret_guard",
            "decision": "allow",
            "reason": "No secrets or credentials detected.",
            "redacted_count": 0,
        }

    is_exec_or_edit = any(
        k in redacted_fields or k.startswith(("tool_input.", "arguments.", "params."))
        for k in ("command", "cmd", "content")
    ) or any(p.endswith((".command", ".cmd", ".content")) for p in redacted_fields)
    decision = "block" if is_exec_or_edit else "warn"
    return {
        "hook": "H7_secret_guard",
        "decision": decision,
        "reason": f"Detected and redacted {total_hits} credential pattern(s).",
        "redacted_count": total_hits,
        "redacted": redacted_fields,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H7 Secret Guard Hook")
    parser.add_argument("--hook", default="H7_secret_guard", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(payload)
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
