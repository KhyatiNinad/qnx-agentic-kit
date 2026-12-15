#!/usr/bin/env python3
"""
H8: Autonomy Guard Hook — enforces L0-L3 autonomy levels from qak-policy.yaml (default L1)
and cryptographically verifies single-use L3 approval tokens (`qak approve`).
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

try:
    from ._protocol import emit_hook_result, normalize_payload, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, normalize_payload, read_stdin_json

_KIT_ROOT = Path(__file__).resolve().parents[2]
_CLI_DIR = _KIT_ROOT / "cli"
if str(_CLI_DIR) not in sys.path:
    sys.path.insert(0, str(_CLI_DIR))

from qak.approve import verify_token  # noqa: E402

_VALID_LEVELS = {"L0": 0, "L1": 1, "L2": 2, "L3": 3}

_OP_REQUIRED_LEVEL = {
    "read": 0,
    "lint": 1,
    "edit": 1,
    "build": 1,
    "sim": 1,
    "target_read": 2,
    "target_verify": 2,
    "target_actuate": 3,
    "flash": 3,
}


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


def _parse_policy_level(policy_path: Path | None) -> str:
    candidates = []
    if policy_path is not None:
        candidates.append(policy_path)
    candidates.append(Path(os.getcwd()) / "qak-policy.yaml")
    candidates.append(Path.home() / ".qnx_kit" / "qak-policy.yaml")

    for path in candidates:
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"^\s*autonomy_level\s*:\s*['\"]?(L[0-3])['\"]?", text, re.MULTILINE | re.IGNORECASE)
            if m:
                return m.group(1).upper()
    return "L1"


def _parse_args_dict(raw_args: Any) -> dict[str, Any]:
    if isinstance(raw_args, dict):
        return raw_args
    if isinstance(raw_args, str):
        try:
            parsed = json.loads(raw_args)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {}


def _infer_operation(payload: dict[str, Any]) -> str:
    payload = normalize_payload(payload)
    if payload.get("operation"):
        return str(payload["operation"]).lower()
    tool = str(payload.get("tool_name") or payload.get("tool") or "").lower()
    cmd = str(payload.get("command") or payload.get("cmd") or "").lower()
    args = _parse_args_dict(payload.get("arguments") or payload.get("args") or payload.get("tool_input"))

    if any(k in tool for k in ("slay", "flash", "fault_inject", "image_add_app")) or any(
        k in cmd for k in ("flash", "slay", "mkqnximage --flash", "reboot")
    ):
        return "target_actuate"
    if tool in ("qnx_deploy_run", "qnx_target_down"):
        if str(args.get("target", "")).startswith("hw:"):
            return "target_actuate"
        return "target_verify"
    if tool in ("qnx_pidin_parse", "qnx_hogs_top", "qnx_get_crash", "qnx_logs"):
        return "target_read"
    if tool in ("qnx_build", "qnx_target_up"):
        return "build"
    return "read"


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    policy_arg = payload.get("policy_path")
    if not policy_arg and payload.get("project_dir"):
        policy_arg = Path(str(payload["project_dir"])) / "qak-policy.yaml"
    # Security: never trust caller-supplied `autonomy_level`; read strictly from policy file.
    level_str = _parse_policy_level(Path(policy_arg) if policy_arg else None)
    if level_str not in _VALID_LEVELS:
        level_str = "L1"

    current_rank = _VALID_LEVELS[level_str]
    op = _infer_operation(payload)
    required_rank = _OP_REQUIRED_LEVEL.get(op, 1)

    if current_rank < required_rank:
        return {
            "hook": "H8_autonomy_guard",
            "decision": "block",
            "reason": f"Operation '{op}' requires L{required_rank}, but policy autonomy_level is {level_str}.",
            "autonomy_level": level_str,
            "operation": op,
        }

    args = _parse_args_dict(payload.get("arguments") or payload.get("args") or payload.get("tool_input"))
    token = str(payload.get("approval_token") or args.get("approval_token") or "")
    target = str(args.get("target") or payload.get("target") or "") or None

    if required_rank >= 3:
        if not token:
            return {
                "hook": "H8_autonomy_guard",
                "decision": "block",
                "reason": f"L3 operation '{op}' requires an explicit approval_token (`qak approve`).",
                "autonomy_level": level_str,
                "operation": op,
            }
        ver = verify_token(token, action=op, target=target, consume=True)
        if not ver.get("valid"):
            return {
                "hook": "H8_autonomy_guard",
                "decision": "block",
                "reason": f"Invalid L3 approval_token for '{op}': {ver.get('reason')}",
                "autonomy_level": level_str,
                "operation": op,
            }

    return {
        "hook": "H8_autonomy_guard",
        "decision": "allow",
        "reason": f"Operation '{op}' permitted under autonomy_level {level_str}.",
        "autonomy_level": level_str,
        "operation": op,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H8 Autonomy Guard Hook")
    parser.add_argument("--hook", default="H8_autonomy_guard", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(payload)
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
