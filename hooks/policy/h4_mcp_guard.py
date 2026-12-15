#!/usr/bin/env python3
"""
H4: MCP Guard Hook — validates prerequisites before deploy/verify MCP tool calls.
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

try:
    from ._protocol import emit_hook_result, normalize_payload, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, normalize_payload, read_stdin_json

# Each entry maps tool_name -> list of required argument groups (tuple = any key in tuple satisfies)
_GUARDED_TOOLS: dict[str, tuple[tuple[str, ...], ...]] = {
    "qnx_deploy_run": (("local_path", "binary"), ("target",)),
    "qnx_target_up": (("arch",),),
    "qnx_build": (("project_dir",),),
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


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    payload = normalize_payload(payload)
    tool_name = str(payload.get("tool_name") or payload.get("tool") or "")
    raw_args = payload.get("arguments") or payload.get("args") or payload.get("tool_input") or {}
    if isinstance(raw_args, str):
        try:
            raw_args = json.loads(raw_args)
        except json.JSONDecodeError:
            raw_args = {}
    args = raw_args if isinstance(raw_args, dict) else {}

    if tool_name not in _GUARDED_TOOLS:
        return {
            "hook": "H4_mcp_guard",
            "decision": "allow",
            "reason": f"Tool '{tool_name or 'unknown'}' requires no H4 prerequisite guard.",
        }

    missing = [
        "/".join(group)
        for group in _GUARDED_TOOLS[tool_name]
        if not any(args.get(k) for k in group)
    ]
    if missing:
        return {
            "hook": "H4_mcp_guard",
            "decision": "block",
            "reason": f"MCP tool '{tool_name}' missing required argument(s): {', '.join(missing)}.",
        }

    if tool_name == "qnx_deploy_run" and str(args.get("target", "")).startswith("hw:"):
        if not args.get("approval_token") and not payload.get("approval_token"):
            return {
                "hook": "H4_mcp_guard",
                "decision": "block",
                "reason": "Hardware target deploy via qnx_deploy_run requires an L3 approval_token.",
            }

    return {
        "hook": "H4_mcp_guard",
        "decision": "allow",
        "reason": f"MCP tool '{tool_name}' prerequisites satisfied.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H4 MCP Tool Guard Hook")
    parser.add_argument("--hook", default="H4_mcp_guard", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(payload)
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
