#!/usr/bin/env python3
"""
H6: RT Reminder Hook — detects RT/deadline keywords and injects RT discipline.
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
    from ._protocol import emit_hook_result, normalize_payload, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, normalize_payload, read_stdin_json

_RT_KEYWORDS_RE = re.compile(
    r"\b(?:deadline|wcet|jitter|latency|real[- ]?time|periodic|isr|interrupt|priority|"
    r"mutex|prio_inherit|sched|fifo|rr|rta|schedulability|trace|kev|tracelogger|"
    r"clock_nanosleep|timer_create|msgsend|mlockall|\d+\s*(?:us|ms|hz|khz))\b",
    re.IGNORECASE,
)

_RT_DISCIPLINE = (
    "RT_DISCIPLINE: (1) Use SCHED_FIFO/SCHED_RR with explicit priority & PTHREAD_PRIO_INHERIT; "
    "(2) No malloc/free or stdio/printf on hot paths; "
    "(3) Run qnx_rt_lint (R01-R09) and record evidence in ~/.qnx_kit/ledger.jsonl; "
    "(4) TIMING_CAVEAT: QEMU timing is relative only."
)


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
    text = str(payload.get("prompt") or payload.get("message") or payload.get("text") or payload.get("raw") or "")
    matches = sorted({m.group(0).lower() for m in _RT_KEYWORDS_RE.finditer(text)})

    if not matches:
        return {
            "hook": "H6_rt_reminder",
            "decision": "allow",
            "reason": "No RT/deadline keywords detected.",
            "keywords": [],
        }

    return {
        "hook": "H6_rt_reminder",
        "decision": "allow",
        "reason": f"RT keywords detected ({', '.join(matches[:8])}); injected RT discipline.",
        "keywords": matches,
        "injected_context": _RT_DISCIPLINE,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H6 RT Prompt Reminder Hook")
    parser.add_argument("--hook", default="H6_rt_reminder", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(normalize_payload(payload))
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
