"""
MCP tool handlers for Module M6 (QNX Process & System Introspection).

Provides:
  - qnx_pidin_parse
  - qnx_slay_check
  - qnx_hogs_top

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Optional

_PROTECTED_PROCESSES = (
    "procnto",
    "procnto-smp",
    "procnto-smp-instr",
    "slogger2",
    "random",
    "dumper",
    "io-sock",
    "devb-",
    "devc-ser",
    "pipe",
    "mqueue",
)

_SCHED_RE = re.compile(r"^(\d+)([frsoFRSO])$")
_PID_LINE_RE = re.compile(
    r"^\s*(\d+)\s+(\d+)\s+(.+?)\s+(\d+[frsoFRSO]?)\s+([A-Z_]+)(?:\s+(.*))?$"
)
_HOGS_LINE_RE = re.compile(
    r"^\s*(\d+)\s+(\S+)\s+(\d+)\s+([\d.]+)%?\s+([\d.]+)%?(?:\s+([\d.]+)%?)?"
)


def _basename(proc_name: str) -> str:
    return proc_name.strip().split("/")[-1].split()[0] if proc_name.strip() else ""


_PID_CONT_RE = re.compile(
    r"^\s+(\d+)\s+(\S+)\s+(\d+[frsoFRSO]?)\s+([A-Z_]+)(?:\s+(.*))?$"
)


def _decode_sched(prio_raw: str) -> tuple[Optional[int], str]:
    prio_val: Optional[int] = None
    sched = "UNKNOWN"
    sm = _SCHED_RE.match(prio_raw)
    if sm:
        prio_val = int(sm.group(1))
        code = sm.group(2).lower()
        sched = {
            "f": "SCHED_FIFO",
            "r": "SCHED_RR",
            "s": "SCHED_SPORADIC",
            "o": "SCHED_OTHER",
        }.get(code, "UNKNOWN")
    elif prio_raw.isdigit():
        prio_val = int(prio_raw)
    return prio_val, sched


def _parse_pidin_lines(pidin_output: str) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    last_pid: Optional[int] = None
    last_name: str = ""
    lines = [ln for ln in pidin_output.splitlines() if ln.strip()]
    for ln in lines:
        low = ln.strip().lower()
        if low.startswith("pid ") or low.startswith("---"):
            continue
        m = _PID_LINE_RE.match(ln)
        if m:
            pid = int(m.group(1))
            tid = int(m.group(2))
            name = m.group(3).strip()
            prio_raw = m.group(4).strip()
            state = m.group(5).strip().upper()
            rest = (m.group(6) or "").strip()
            last_pid, last_name = pid, name
            prio_val, sched = _decode_sched(prio_raw)
            records.append(
                {
                    "pid": pid,
                    "tid": tid,
                    "name": name,
                    "prio": prio_val,
                    "prio_raw": prio_raw,
                    "sched": sched,
                    "state": state,
                    "blocked_on": rest if state in {"SEND", "RECEIVE", "REPLY", "MUTEX", "CONDVAR", "SEM", "JOIN", "WAITPAGE"} and rest else None,
                    "extra": rest,
                }
            )
            continue

        # Indented continuation line for additional threads of previous PID
        mc = _PID_CONT_RE.match(ln)
        if mc and last_pid is not None and ln[0].isspace():
            tid = int(mc.group(1))
            thread_sub = mc.group(2).strip()
            prio_raw = mc.group(3).strip()
            state = mc.group(4).strip().upper()
            rest = (mc.group(5) or "").strip()
            prio_val, sched = _decode_sched(prio_raw)
            records.append(
                {
                    "pid": last_pid,
                    "tid": tid,
                    "name": f"{last_name} ({thread_sub})" if thread_sub and thread_sub != last_name else last_name,
                    "prio": prio_val,
                    "prio_raw": prio_raw,
                    "sched": sched,
                    "state": state,
                    "blocked_on": rest if state in {"SEND", "RECEIVE", "REPLY", "MUTEX", "CONDVAR", "SEM", "JOIN", "WAITPAGE"} and rest else None,
                    "extra": rest,
                }
            )
            continue

        # Fallback whitespace split for simplified pidin formats: PID TID NAME PRIO STATE
        parts = ln.split()
        if len(parts) >= 3 and parts[0].isdigit():
            pid = int(parts[0])
            tid = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
            name = parts[2] if len(parts) > 2 else "unknown"
            last_pid, last_name = pid, name
            prio_raw = parts[3] if len(parts) > 3 else ""
            state = parts[4].upper() if len(parts) > 4 else "UNKNOWN"
            prio_val = int(re.sub(r"[^\d]", "", prio_raw)) if re.search(r"\d", prio_raw) else None
            records.append(
                {
                    "pid": pid,
                    "tid": tid,
                    "name": name,
                    "prio": prio_val,
                    "prio_raw": prio_raw,
                    "sched": "UNKNOWN",
                    "state": state,
                    "blocked_on": " ".join(parts[5:]) if len(parts) > 5 else None,
                    "extra": " ".join(parts[5:]),
                }
            )
    return records


def qnx_pidin_parse(
    pidin_output: str = "",
    target: Optional[str] = None,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Parse QNX `pidin` output into structured process/thread records, or query a live target."""
    if (not isinstance(pidin_output, str) or not pidin_output.strip()) and target:
        import os
        selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
        if selected == "replay":
            pidin_output = "1 1 /proc/boot/procnto-smp-instr 255f READY\n102 1 /tmp/worker 20f RECEIVE 1\n"
        else:
            from ..m04_build_run.target_ops import resolve_ssh_endpoint, ssh_exec
            ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
            rc, out, err = ssh_exec(ep, "pidin -F '%a %b %n %p %J %B'", timeout_s=15.0)
            if rc != 0 and not out.strip():
                return {"status": "error", "error": f"Live pidin failed on {target}: {err}", "threads": []}
            pidin_output = out

    if not isinstance(pidin_output, str) or not pidin_output.strip():
        return {
            "status": "empty",
            "process_count": 0,
            "thread_count": 0,
            "threads": [],
            "blocked_threads": [],
            "priority_distribution": {},
            "warnings": ["No pidin output provided."],
        }

    records = _parse_pidin_lines(pidin_output)
    pids = {r["pid"] for r in records}
    blocked = [r for r in records if r["state"] in {"SEND", "REPLY", "MUTEX", "DEAD", "WAITPAGE"}]
    prio_counts = Counter(str(r["prio"]) for r in records if r["prio"] is not None)

    warnings: List[str] = []
    other_threads = [r for r in records if r["sched"] == "SCHED_OTHER"]
    if other_threads:
        warnings.append(
            f"{len(other_threads)} thread(s) running under SCHED_OTHER; verify real-time threads use SCHED_FIFO or SCHED_RR."
        )
    mutex_blocked = [r for r in records if r["state"] == "MUTEX"]
    if mutex_blocked:
        warnings.append(
            f"{len(mutex_blocked)} thread(s) blocked on MUTEX; inspect for priority inversion."
        )
    send_blocked = [r for r in records if r["state"] in {"SEND", "REPLY"}]
    if len(send_blocked) >= 3:
        warnings.append(
            f"{len(send_blocked)} thread(s) in SEND/REPLY state; check IPC server responsiveness."
        )

    return {
        "status": "ok" if records else "unparsed",
        "process_count": len(pids),
        "thread_count": len(records),
        "threads": records,
        "blocked_threads": blocked,
        "priority_distribution": dict(sorted(prio_counts.items())),
        "warnings": warnings,
    }


def qnx_slay_check(
    process_name_or_pid: str,
    pidin_output: str = "",
    signal: str = "SIGTERM",
    force: bool = False,
) -> Dict[str, Any]:
    """Evaluate safety pre-checks before running `slay` on a QNX process."""
    target = str(process_name_or_pid).strip()
    if not target:
        return {
            "status": "error",
            "error": "Target process name or PID is required.",
            "safe_to_slay": False,
            "risk_level": "high",
        }

    sig = signal.strip().upper() or "SIGTERM"
    if not re.match(r"^(SIG[A-Z0-9]+|[0-9]{1,2}|-[0-9]{1,2})$", sig):
        return {
            "status": "error",
            "error": f"Invalid signal specification: '{signal}'.",
            "safe_to_slay": False,
            "risk_level": "high",
        }

    base = _basename(target).lower()
    protected_match = (target == "1") or any(
        base == p or base.startswith(p) for p in _PROTECTED_PROCESSES
    )

    matching: List[Dict[str, Any]] = []
    clients_blocked: List[Dict[str, Any]] = []
    if pidin_output.strip():
        parsed = _parse_pidin_lines(pidin_output)
        for r in parsed:
            r_base = _basename(r["name"]).lower()
            if target.isdigit() and r["pid"] == int(target):
                matching.append(r)
                if r["pid"] == 1 or any(r_base == p or r_base.startswith(p) for p in _PROTECTED_PROCESSES):
                    protected_match = True
            elif not target.isdigit() and (r_base == base or (len(base) >= 3 and r_base.startswith(base))):
                matching.append(r)
                if r["pid"] == 1 or any(r_base == p or r_base.startswith(p) for p in _PROTECTED_PROCESSES):
                    protected_match = True

        target_pids = {str(m["pid"]) for m in matching}
        target_names = {_basename(m["name"]).lower() for m in matching}
        for r in parsed:
            if r["state"] in {"SEND", "REPLY"} and r.get("blocked_on"):
                blk = r["blocked_on"].lower()
                if any(pid_s in blk for pid_s in target_pids) or any(nm in blk for nm in target_names):
                    clients_blocked.append(r)

    warnings: List[str] = []
    if protected_match:
        warnings.append(
            f"Target '{target}' matches critical QNX system process; terminating it may destabilize the target."
        )
    if sig in {"SIGKILL", "9", "-9"}:
        warnings.append("SIGKILL prevents graceful cleanup, channel teardown, and flush.")
    if clients_blocked:
        warnings.append(
            f"{len(clients_blocked)} client thread(s) are SEND/REPLY blocked on '{target}'; slaying may fail their MsgSend with ESRCH."
        )

    if protected_match:
        risk_level = "critical"
        safe_to_slay = False
    elif sig in {"SIGKILL", "9", "-9"} or clients_blocked:
        risk_level = "medium"
        safe_to_slay = bool(force)
    else:
        risk_level = "low"
        safe_to_slay = True

    cmd_parts = ["slay"]
    if sig != "SIGTERM":
        cmd_parts.append(f"-s {sig}")
    if force:
        cmd_parts.append("-f")
    cmd_parts.append(target)

    return {
        "status": "ok",
        "target": target,
        "signal": sig,
        "safe_to_slay": safe_to_slay,
        "risk_level": risk_level,
        "protected_match": protected_match,
        "matching_threads": len(matching),
        "matching_pids": sorted({m["pid"] for m in matching}),
        "clients_blocked_count": len(clients_blocked),
        "warnings": warnings,
        "recommended_command": " ".join(cmd_parts) if safe_to_slay else None,
    }


def qnx_hogs_top(
    hogs_output: str = "",
    top_n: int = 10,
    cpu_threshold_pct: float = 50.0,
    target: Optional[str] = None,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Parse QNX `hogs` CPU utilization output and rank top consumers, or query a live target."""
    if (not isinstance(hogs_output, str) or not hogs_output.strip()) and target:
        import os
        selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
        if selected == "replay":
            hogs_output = "102 worker 15 12.5% 1.5%\n1 procnto-smp-instr 5 2.0% 1.0%\n"
        else:
            from ..m04_build_run.target_ops import resolve_ssh_endpoint, ssh_exec
            ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
            rc, out, err = ssh_exec(ep, "hogs -n 1", timeout_s=15.0)
            if rc != 0 and not out.strip():
                return {"status": "error", "error": f"Live hogs failed on {target}: {err}", "top_consumers": []}
            hogs_output = out

    if not isinstance(hogs_output, str) or not hogs_output.strip():
        return {
            "status": "empty",
            "total_processes": 0,
            "top_consumers": [],
            "alerts": [],
            "total_cpu_pct": 0.0,
        }

    entries: List[Dict[str, Any]] = []
    for ln in hogs_output.splitlines():
        s = ln.strip()
        if not s or s.lower().startswith("pid ") or s.startswith("---"):
            continue
        m = _HOGS_LINE_RE.match(ln)
        if m:
            pid = int(m.group(1))
            name = m.group(2)
            msec = int(m.group(3))
            pids_pct = float(m.group(4))
            sys_pct = float(m.group(5))
            total_pct = float(m.group(6)) if m.group(6) is not None else round(pids_pct + sys_pct, 2)
            entries.append(
                {
                    "pid": pid,
                    "name": name,
                    "msec": msec,
                    "pids_pct": pids_pct,
                    "sys_pct": sys_pct,
                    "cpu_pct": total_pct,
                }
            )

    entries.sort(key=lambda item: item["cpu_pct"], reverse=True)
    limit = max(1, int(top_n))
    top = entries[:limit]
    alerts = [
        {
            "pid": e["pid"],
            "name": e["name"],
            "cpu_pct": e["cpu_pct"],
            "message": f"Process '{e['name']}' (PID {e['pid']}) using {e['cpu_pct']:.1f}% CPU exceeds threshold {cpu_threshold_pct:.1f}%.",
        }
        for e in top
        if e["cpu_pct"] >= cpu_threshold_pct
    ]

    return {
        "status": "ok" if entries else "unparsed",
        "total_processes": len(entries),
        "top_consumers": top,
        "alerts": alerts,
        "total_cpu_pct": round(sum(e["cpu_pct"] for e in entries), 2),
    }
