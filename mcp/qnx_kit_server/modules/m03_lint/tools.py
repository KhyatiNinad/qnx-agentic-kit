"""
MCP tool handlers for Module M3 (Real-Time Lint Engine).

Provides `qnx_rt_lint` and `qnx_rt_lint_explain`.
Python 3.10+ stdlib only.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import subprocess
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional

from .engine import LintEngine, LintFinding

_RULE_CATALOG: Dict[str, Dict[str, str]] = {
    "R01": {
        "rule_id": "R01",
        "title": "Channel created with _NTO_CHF_FIXED_PRIORITY",
        "severity": "error",
        "description": (
            "Creating a channel with _NTO_CHF_FIXED_PRIORITY disables priority "
            "inheritance for MsgSend() callers. A low-priority server thread "
            "will not inherit the priority of a high-priority client, creating "
            "unbounded priority inversion."
        ),
        "bad_example": "int chid = ChannelCreate(_NTO_CHF_FIXED_PRIORITY);",
        "good_example": "int chid = ChannelCreate(0); /* priority inheritance enabled */",
        "fix": (
            "Remove _NTO_CHF_FIXED_PRIORITY from ChannelCreate() / ChannelCreate_r() "
            "flags unless fixed-priority server scheduling is explicitly required and "
            "bounded."
        ),
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
            "topic/c/channelcreate.html"
        ),
    },
    "R02": {
        "rule_id": "R02",
        "title": "Mutex created with PTHREAD_PRIO_NONE protocol",
        "severity": "error",
        "description": (
            "PTHREAD_PRIO_NONE disables priority inheritance and priority ceiling "
            "on a mutex. A high-priority thread blocking on a mutex held by a "
            "low-priority thread can suffer unbounded priority inversion."
        ),
        "bad_example": "pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_NONE);",
        "good_example": "pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);",
        "fix": (
            "Use PTHREAD_PRIO_INHERIT (or PTHREAD_PRIO_PROTECT) in "
            "pthread_mutexattr_setprotocol()."
        ),
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
            "topic/p/pthread_mutexattr_setprotocol.html"
        ),
    },
    "R03": {
        "rule_id": "R03",
        "title": "Dynamic memory allocation in hot path",
        "severity": "warning",
        "description": (
            "Calling malloc/calloc/realloc/free/new/delete inside while(1), "
            "for(;;), or // rt:hot regions introduces non-deterministic heap "
            "lock contention and page-fault latency."
        ),
        "bad_example": "while (1) {\n    void *buf = malloc(256);\n    free(buf);\n}",
        "good_example": "void *buf = malloc(256);\nwhile (1) {\n    /* reuse pre-allocated buf */\n}",
        "fix": (
            "Pre-allocate buffers during initialization before entering the "
            "periodic/event loop, or use a fixed-size lock-free pool."
        ),
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.user_guide/"
            "topic/memory_management.html"
        ),
    },
    "R04": {
        "rule_id": "R04",
        "title": "MsgSend without preceding TimerTimeout in function scope",
        "severity": "warning",
        "description": (
            "MsgSend() blocks until the server replies. Without a preceding "
            "TimerTimeout() in the same function, a stalled or crashed server "
            "can block the real-time client indefinitely."
        ),
        "bad_example": "int send_cmd(int coid, void *msg, size_t len) {\n    return MsgSend(coid, msg, len, NULL, 0);\n}",
        "good_example": (
            "int send_cmd(int coid, void *msg, size_t len) {\n"
            "    uint64_t t = 1000000ULL;\n"
            "    TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY, NULL, &t, NULL);\n"
            "    return MsgSend(coid, msg, len, NULL, 0);\n"
            "}"
        ),
        "fix": (
            "Call TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | "
            "_NTO_TIMEOUT_REPLY, ...) before MsgSend() to bound blocking time."
        ),
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
            "topic/t/timertimeout.html"
        ),
    },
    "R05": {
        "rule_id": "R05",
        "title": "sleep/usleep/nanosleep used for periodic timing",
        "severity": "warning",
        "description": (
            "Relative sleep calls accumulate drift and jitter because each "
            "period is measured from wakeup rather than an absolute clock edge."
        ),
        "bad_example": "while (1) {\n    do_work();\n    usleep(10000);\n}",
        "good_example": (
            "timer_create(CLOCK_MONOTONIC, &ev, &tid);\n"
            "timer_settime(tid, 0, &its, NULL);\n"
            "while (1) {\n    MsgReceivePulse(chid, &pulse, sizeof(pulse), NULL);\n    do_work();\n}"
        ),
        "fix": (
            "Replace sleep/usleep/nanosleep with a CLOCK_MONOTONIC interval "
            "timer (timer_create + timer_settime) delivering a pulse to MsgReceive()."
        ),
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
            "topic/t/timer_create.html"
        ),
    },
    "R06": {
        "rule_id": "R06",
        "title": "Unchecked return value of critical RT/IPC call",
        "severity": "warning",
        "description": (
            "Ignoring the return value of MsgSend, MsgReceive, pthread_create, "
            "or pthread_mutex_lock hides IPC failures, thread creation errors, "
            "or mutex lock failures."
        ),
        "bad_example": "pthread_mutex_lock(&mtx);",
        "good_example": "int rc = pthread_mutex_lock(&mtx);\nif (rc != EOK) { /* handle error */ }",
        "fix": "Assign the return value to a variable and check for errors.",
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
            "topic/m/msgsend.html"
        ),
    },
    "R07": {
        "rule_id": "R07",
        "title": "pthread_create without pthread_attr_setschedpolicy",
        "severity": "warning",
        "description": (
            "Spawning a thread without calling pthread_attr_setschedpolicy() "
            "causes it to inherit the caller's policy (often SCHED_OTHER), "
            "which lacks hard real-time guarantees."
        ),
        "bad_example": "pthread_create(&tid, NULL, rt_worker, NULL);",
        "good_example": (
            "pthread_attr_init(&attr);\n"
            "pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED);\n"
            "pthread_attr_setschedpolicy(&attr, SCHED_FIFO);\n"
            "pthread_create(&tid, &attr, rt_worker, NULL);"
        ),
        "fix": (
            "Initialize pthread_attr_t, set PTHREAD_EXPLICIT_SCHED, and call "
            "pthread_attr_setschedpolicy() (e.g. SCHED_FIFO) and "
            "pthread_attr_setschedparam() before pthread_create()."
        ),
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
            "topic/p/pthread_attr_setschedpolicy.html"
        ),
    },
    "R08": {
        "rule_id": "R08",
        "title": "Real-time thread pattern without mlockall()",
        "severity": "warning",
        "description": (
            "Real-time threads/timers are used in this file, but mlockall() "
            "is never called. Demand paging or page-outs can cause millisecond "
            "latency spikes on first access."
        ),
        "bad_example": "int main(void) {\n    /* spawns SCHED_FIFO thread without mlockall */\n}",
        "good_example": "int main(void) {\n    mlockall(MCL_CURRENT | MCL_FUTURE);\n    /* spawn SCHED_FIFO thread */\n}",
        "fix": "Call mlockall(MCL_CURRENT | MCL_FUTURE) during startup.",
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/"
            "topic/m/mlockall.html"
        ),
    },
    "R09": {
        "rule_id": "R09",
        "title": "Blocking I/O (printf/fprintf/slog2f) in hot path",
        "severity": "warning",
        "description": (
            "Calling stdio or slog2 functions inside while(1), for(;;), or "
            "// rt:hot regions acquires locks and performs blocking write "
            "syscalls with variable latency."
        ),
        "bad_example": "while (1) {\n    printf(\"tick\\n\");\n}",
        "good_example": "while (1) {\n    ring_buf_push(&log_rb, EVENT_TICK);\n}",
        "fix": (
            "Push events to a lock-free ring buffer in the hot path and flush "
            "to stdout/slog2 from a low-priority background thread."
        ),
        "docs_link": (
            "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.user_guide/"
            "topic/debugging.html"
        ),
    },
}


_ENGINE_SINGLETON: Optional[LintEngine] = None


def _get_engine() -> LintEngine:
    global _ENGINE_SINGLETON
    if _ENGINE_SINGLETON is None:
        _ENGINE_SINGLETON = LintEngine()
    return _ENGINE_SINGLETON


def _git_changed_lines(file_path: Path) -> Optional[set[int]]:
    """Return 1-based line numbers changed in git diff for file_path, or None if untracked/non-git."""
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", str(file_path)],
            cwd=str(file_path.parent),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if tracked.returncode != 0:
            return None
        proc = subprocess.run(
            ["git", "diff", "-U0", "--", str(file_path)],
            cwd=str(file_path.parent),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return None
        if not proc.stdout:
            return set()
        changed: set[int] = set()
        for line in proc.stdout.splitlines():
            if line.startswith("@@"):
                # Format: @@ -old +new_start[,new_count] @@
                parts = line.split("+")
                if len(parts) < 2:
                    continue
                new_spec = parts[1].split(" ")[0]
                if "," in new_spec:
                    start_s, count_s = new_spec.split(",", 1)
                    start, count = int(start_s), int(count_s)
                else:
                    start, count = int(new_spec), 1
                if count == 0:
                    continue
                for ln in range(start, start + count):
                    changed.add(ln)
        return changed
    except Exception:  # noqa: BLE001
        return None


def qnx_rt_lint(
    source_code: Optional[str] = None,
    file_path: Optional[str] = None,
    changed_only: bool = False,
) -> dict:
    """Run the QNX 8.0 real-time lint engine on source code or a file.

    Args:
        source_code: Raw C/C++ source text. Used directly if provided.
        file_path: Path to a C/C++ file on disk. Read if ``source_code`` is None.
        changed_only: When True and ``file_path`` is provided, filter findings
            to lines modified in the current ``git diff``.

    Returns:
        Dict with keys ``findings`` (list of finding dicts), ``summary``
        (``total``, ``by_severity``, ``by_rule``), and ``clean`` (bool).
    """
    filename = file_path or ""
    if source_code is None:
        if not file_path:
            return {
                "error": "Either source_code or file_path must be provided.",
                "findings": [],
                "summary": {"total": 0, "by_severity": {}, "by_rule": {}},
                "clean": True,
            }
        path = Path(file_path)
        if not path.is_file():
            return {
                "error": f"File not found: {file_path}",
                "findings": [],
                "summary": {"total": 0, "by_severity": {}, "by_rule": {}},
                "clean": True,
            }
        source_code = path.read_text(encoding="utf-8", errors="replace")

    engine = _get_engine()
    findings: List[LintFinding] = engine.run(source_code, filename=filename)

    if changed_only and file_path:
        changed = _git_changed_lines(Path(file_path))
        if changed is not None:
            findings = [f for f in findings if f.line_no in changed]

    active_findings = [f for f in findings if not f.suppressed]

    by_severity: Dict[str, int] = {}
    by_rule: Dict[str, int] = {}
    for f in active_findings:
        by_severity[f.severity] = by_severity.get(f.severity, 0) + 1
        by_rule[f.rule_id] = by_rule.get(f.rule_id, 0) + 1

    return {
        "findings": [asdict(f) for f in findings],
        "summary": {
            "total": len(active_findings),
            "suppressed": len(findings) - len(active_findings),
            "by_severity": by_severity,
            "by_rule": by_rule,
        },
        "clean": len(active_findings) == 0,
    }


def qnx_rt_lint_explain(rule_id: str) -> dict:
    """Return rule description, bad/good examples, fix, and docs link.

    Args:
        rule_id: Rule identifier (e.g. ``"R01"``).

    Returns:
        Structured dictionary describing the rule, or ``status="not_found"``
        if the rule ID is unknown.
    """
    key = (rule_id or "").strip().upper()
    if key in _RULE_CATALOG:
        return {"status": "ok", **_RULE_CATALOG[key]}
    return {
        "status": "not_found",
        "rule_id": rule_id,
        "available_rules": sorted(_RULE_CATALOG.keys()),
    }
