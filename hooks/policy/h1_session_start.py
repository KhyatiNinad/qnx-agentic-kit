#!/usr/bin/env python3
"""
H1: Session Start Hook — checks QNX SDP 8.0 environment and qak-policy.yaml.
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

try:
    from ._protocol import emit_hook_result, normalize_payload, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, normalize_payload, read_stdin_json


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


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    qnx_host = os.environ.get("QNX_HOST", "")
    qnx_target = os.environ.get("QNX_TARGET", "")
    has_qcc = shutil.which("qcc") is not None
    has_qemu = shutil.which("qemu-system-x86_64") is not None or shutil.which("qemu-system-aarch64") is not None

    cwd = Path(payload.get("cwd") or os.getcwd())
    policy_exists = (cwd / "qak-policy.yaml").is_file() or (Path.home() / ".qnx_kit" / "qak-policy.yaml").is_file()

    missing = []
    if not qnx_host:
        missing.append("QNX_HOST")
    if not qnx_target:
        missing.append("QNX_TARGET")
    if not has_qcc:
        missing.append("qcc")

    env_summary = {
        "QNX_HOST": qnx_host or None,
        "QNX_TARGET": qnx_target or None,
        "qcc": has_qcc,
        "qemu": has_qemu,
        "policy_file": policy_exists,
        "timing_caveat": "QEMU timing is relative only",
    }

    if missing:
        return {
            "hook": "H1_session_start",
            "decision": "warn",
            "reason": f"QNX SDP environment incomplete (missing: {', '.join(missing)}). Source qnxsdp-env.sh or use QEMU/offline fixtures.",
            "environment": env_summary,
        }

    return {
        "hook": "H1_session_start",
        "decision": "allow",
        "reason": "QNX SDP 8.0 environment detected and ready.",
        "environment": env_summary,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H1 Session Start Hook")
    parser.add_argument("--hook", default="H1_session_start", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(normalize_payload(payload))
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
