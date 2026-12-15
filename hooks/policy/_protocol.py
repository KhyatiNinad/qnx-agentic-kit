"""Shared stdin/stdout protocol helpers for QNX Agentic Kit policy hooks (H1-H8).

Keeps `evaluate(payload)` pure and backwards-compatible for unit tests while
supporting live Claude Code, Codex CLI, and Cursor hook JSON payloads.

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import sys
from typing import Any

_CURSOR_EVENTS = {
    "sessionStart",
    "sessionEnd",
    "preToolUse",
    "postToolUse",
    "beforeShellExecution",
    "afterShellExecution",
    "beforeMCPExecution",
    "afterMCPExecution",
    "afterFileEdit",
    "beforeSubmitPrompt",
    "stop",
}


def read_stdin_json() -> dict[str, Any]:
    """Read optional JSON payload from stdin without blocking on TTY."""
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


def normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Lift nested `tool_input` / `cwd` fields from live harness payloads."""
    if not isinstance(payload, dict):
        return {}
    norm = dict(payload)
    tool_input = norm.get("tool_input")
    if isinstance(tool_input, str):
        try:
            parsed = json.loads(tool_input)
            if isinstance(parsed, dict):
                tool_input = parsed
        except json.JSONDecodeError:
            tool_input = {}
    if isinstance(tool_input, dict):
        for key in ("command", "cmd", "file_path", "path", "content", "target", "local_path", "binary", "approval_token"):
            if key not in norm and key in tool_input:
                norm[key] = tool_input[key]
        if "arguments" not in norm and "args" not in norm:
            norm["arguments"] = tool_input
    if "project_dir" not in norm and norm.get("cwd"):
        norm["project_dir"] = norm["cwd"]
    return norm


def is_harness_envelope(payload: dict[str, Any]) -> bool:
    """Return True when payload originates from Claude Code / Codex / Cursor hook runner."""
    return isinstance(payload, dict) and (
        "hook_event_name" in payload
        or "session_id" in payload
        or "tool_input" in payload
        or "cursor_version" in payload
    )


def _is_cursor_envelope(payload: dict[str, Any]) -> bool:
    event_name = str(payload.get("hook_event_name") or "")
    return "cursor_version" in payload or event_name in _CURSOR_EVENTS


def emit_hook_result(
    payload: dict[str, Any],
    res: dict[str, Any],
    *,
    block_exit_code: int = 1,
) -> int:
    """Emit either native harness hook JSON or raw kit result JSON and return exit code."""
    if not is_harness_envelope(payload):
        print(json.dumps(res))
        return block_exit_code if res.get("decision") == "block" else 0

    event_name = str(payload.get("hook_event_name") or "")
    decision = str(res.get("decision") or "allow")
    reason = str(res.get("reason") or "")
    injected = res.get("injected_context")

    if _is_cursor_envelope(payload):
        if event_name in ("beforeShellExecution", "beforeMCPExecution", "preToolUse"):
            if decision == "block":
                print(json.dumps({"permission": "deny", "user_message": reason, "agent_message": reason}))
                print(reason, file=sys.stderr)
                return 2
            out: dict[str, Any] = {"permission": "allow"}
            if decision == "warn" and reason:
                out["agent_message"] = reason
            print(json.dumps(out))
            return 0
        if event_name in ("afterFileEdit", "postToolUse"):
            out = {}
            if injected or (decision == "warn" and reason):
                out["additional_context"] = str(injected or reason)
            print(json.dumps(out))
            return 0
        if decision == "block":
            print(json.dumps({"continue": False, "user_message": reason}))
            print(reason, file=sys.stderr)
            return 2
        out = {"continue": True}
        if injected or (decision == "warn" and reason):
            out["additional_context"] = str(injected or reason)
        print(json.dumps(out))
        return 0

    if decision == "block":
        if event_name == "PreToolUse":
            out = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
            print(json.dumps(out))
            print(reason, file=sys.stderr)
            return 2
        if event_name == "Stop":
            print(json.dumps({"decision": "block", "reason": reason}))
            return 0
        print(json.dumps({"continue": False, "stopReason": reason}))
        print(reason, file=sys.stderr)
        return 2

    out = {"continue": True}
    if decision == "warn" and reason:
        out["systemMessage"] = reason
    if injected and event_name in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse"):
        out["hookSpecificOutput"] = {
            "hookEventName": event_name,
            "additionalContext": str(injected),
        }
    elif decision == "warn" and reason and event_name in ("SessionStart", "UserPromptSubmit", "PostToolUse"):
        out["hookSpecificOutput"] = {
            "hookEventName": event_name,
            "additionalContext": reason,
        }
    print(json.dumps(out))
    return 0
