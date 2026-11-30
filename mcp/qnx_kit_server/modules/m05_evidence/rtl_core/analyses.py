"""
Six real-time trace analysis kinds for Module M5 (RT Evidence).

Supported kinds:
  - latency_distribution
  - jitter_bounds
  - deadline_misses
  - priority_inversions
  - cpu_utilization
  - ipc_blocking

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence

from .ingest import build_task_profiles
from .model import TaskProfile, TraceEvent
from .statistics import percentile

SUPPORTED_ANALYSES = (
    "latency_distribution",
    "jitter_bounds",
    "deadline_misses",
    "priority_inversions",
    "cpu_utilization",
    "ipc_blocking",
)

_BLOCKED_STATES = {"THMUTEX", "THCONDVAR", "THSEND", "THREPLY", "THSEM", "THWAIT"}
_RUNNING_STATES = {"THRUNNING", "RUNNING"}


def analyze_latency_distribution(
    events: Sequence[TraceEvent],
    tasks: Optional[Sequence[TaskProfile]] = None,
    bins: int = 10,
) -> Dict[str, Any]:
    """Compute per-task and overall execution/latency distribution."""
    profiles = list(tasks) if tasks is not None else build_task_profiles(events)
    all_samples: List[float] = []
    per_task: List[Dict[str, Any]] = []

    for t in profiles:
        samples = sorted(t.latencies_us) if t.latencies_us else ([t.wcet_us] if t.wcet_us > 0 else [])
        if not samples:
            continue
        all_samples.extend(samples)
        mean_v = sum(samples) / len(samples)
        var_v = sum((x - mean_v) ** 2 for x in samples) / len(samples)
        per_task.append({
            "tid": t.tid,
            "name": t.name,
            "count": len(samples),
            "min_us": round(samples[0], 4),
            "mean_us": round(mean_v, 4),
            "p50_us": round(percentile(samples, 50.0), 4),
            "p95_us": round(percentile(samples, 95.0), 4),
            "p99_us": round(percentile(samples, 99.0), 4),
            "max_us": round(samples[-1], 4),
            "std_dev_us": round(math.sqrt(var_v), 4),
        })

    all_sorted = sorted(all_samples)
    histogram: List[Dict[str, Any]] = []
    if all_sorted:
        lo, hi = all_sorted[0], all_sorted[-1]
        span = hi - lo if hi > lo else 1.0
        width = span / max(1, bins)
        counts = [0] * max(1, bins)
        for v in all_sorted:
            idx = min(len(counts) - 1, int((v - lo) / width))
            counts[idx] += 1
        for i, c in enumerate(counts):
            histogram.append({
                "bin_low_us": round(lo + i * width, 4),
                "bin_high_us": round(lo + (i + 1) * width, 4),
                "count": c,
            })

    overall = {}
    if all_sorted:
        mean_all = sum(all_sorted) / len(all_sorted)
        overall = {
            "count": len(all_sorted),
            "min_us": round(all_sorted[0], 4),
            "mean_us": round(mean_all, 4),
            "p50_us": round(percentile(all_sorted, 50.0), 4),
            "p95_us": round(percentile(all_sorted, 95.0), 4),
            "p99_us": round(percentile(all_sorted, 99.0), 4),
            "max_us": round(all_sorted[-1], 4),
        }

    return {
        "kind": "latency_distribution",
        "overall": overall,
        "per_task": per_task,
        "histogram": histogram,
    }


def analyze_jitter_bounds(
    events: Sequence[TraceEvent],
    tasks: Optional[Sequence[TaskProfile]] = None,
) -> Dict[str, Any]:
    """Compute per-task jitter bounds and period stability."""
    profiles = list(tasks) if tasks is not None else build_task_profiles(events)
    per_task: List[Dict[str, Any]] = []
    max_jitter = 0.0

    for t in profiles:
        max_jitter = max(max_jitter, t.jitter_us)
        spread = round(t.wcet_us - t.min_exec_us, 4) if t.min_exec_us > 0 else 0.0
        per_task.append({
            "tid": t.tid,
            "name": t.name,
            "priority": t.priority,
            "period_us": t.period_us,
            "jitter_us": t.jitter_us,
            "exec_spread_us": spread,
            "jitter_pct_of_period": round((t.jitter_us / t.period_us) * 100.0, 4) if t.period_us > 0 else 0.0,
        })

    return {
        "kind": "jitter_bounds",
        "max_jitter_us": round(max_jitter, 4),
        "per_task": per_task,
    }


def analyze_deadline_misses(
    events: Sequence[TraceEvent],
    tasks: Optional[Sequence[TaskProfile]] = None,
) -> Dict[str, Any]:
    """Identify explicit deadline-miss events and execution overruns beyond deadline."""
    profiles = list(tasks) if tasks is not None else build_task_profiles(events)
    deadline_by_tid = {t.tid: t.effective_deadline_us() for t in profiles}
    miss_events: List[Dict[str, Any]] = []

    for ev in events:
        etype = ev.event_type.upper()
        data = ev.data or {}
        if etype in ("DEADLINE_MISS", "MISS") or data.get("miss") or data.get("deadline_miss"):
            miss_events.append({
                "timestamp_ns": ev.timestamp_ns,
                "tid": ev.tid,
                "name": ev.name or f"tid_{ev.tid}",
                "overrun_us": data.get("overrun_us", 0.0),
                "source": "explicit_event",
            })
        else:
            lat = next((data[k] for k in ("latency_us", "duration_us", "exec_us") if data.get(k) is not None), None)
            dl = deadline_by_tid.get(ev.tid, 0.0)
            if lat is not None and dl > 0 and float(lat) > dl:
                miss_events.append({
                    "timestamp_ns": ev.timestamp_ns,
                    "tid": ev.tid,
                    "name": ev.name or f"tid_{ev.tid}",
                    "overrun_us": round(float(lat) - dl, 4),
                    "source": "latency_exceeded_deadline",
                })

    per_task = [
        {
            "tid": t.tid,
            "name": t.name,
            "misses": t.misses,
            "sample_count": t.sample_count,
            "deadline_us": t.effective_deadline_us(),
        }
        for t in profiles
    ]
    total_misses = max(sum(t.misses for t in profiles), len(miss_events))
    return {
        "kind": "deadline_misses",
        "total_misses": total_misses,
        "clean": total_misses == 0,
        "per_task": per_task,
        "miss_events": miss_events,
    }


def analyze_priority_inversions(events: Sequence[TraceEvent]) -> Dict[str, Any]:
    """Detect priority inversion windows where a higher-priority task waits while a lower-priority task runs."""
    ordered = sorted(events, key=lambda e: e.timestamp_ns)
    running_on_cpu: Dict[int, TraceEvent] = {}
    blocked_tasks: Dict[int, TraceEvent] = {}
    inversions: List[Dict[str, Any]] = []

    for ev in ordered:
        etype = ev.event_type.upper()
        data = ev.data or {}

        if etype == "PRIORITY_INVERSION" or data.get("priority_inversion"):
            inversions.append({
                "timestamp_ns": ev.timestamp_ns,
                "cpu": ev.cpu,
                "high_tid": data.get("high_tid", ev.tid),
                "low_tid": data.get("low_tid", 0),
                "duration_us": float(data.get("duration_us", 0.0)),
                "source": "explicit_event",
            })
            continue

        if etype in ("THMUTEX", "MUTEX"):
            if ev.priority > 0:
                blocked_tasks[ev.tid] = ev
        elif etype in _RUNNING_STATES:
            blocked_tasks.pop(ev.tid, None)
            running_on_cpu[ev.cpu] = ev
            # Check if any mutex-blocked task has strictly higher priority than this running task
            for b_tid, b_ev in blocked_tasks.items():
                owner_tid = (b_ev.data or {}).get("owner_tid")
                if owner_tid is not None and int(owner_tid) != ev.tid:
                    continue
                if b_ev.priority > ev.priority > 0:
                    dur_us = max(0.0, (ev.timestamp_ns - b_ev.timestamp_ns) / 1000.0)
                    inversions.append({
                        "timestamp_ns": ev.timestamp_ns,
                        "cpu": ev.cpu,
                        "high_tid": b_tid,
                        "high_name": b_ev.name,
                        "high_priority": b_ev.priority,
                        "low_tid": ev.tid,
                        "low_name": ev.name,
                        "low_priority": ev.priority,
                        "duration_us": round(dur_us, 4),
                        "source": "inferred_state",
                    })
        elif etype in ("IDLE", "THDEAD", "THSTOPPED", "THWAIT", "THCONDVAR", "THSLEEP", "THNANOSLEEP"):
            blocked_tasks.pop(ev.tid, None)
            if etype == "IDLE":
                running_on_cpu.pop(ev.cpu, None)

    max_inv_us = max((inv["duration_us"] for inv in inversions), default=0.0)
    return {
        "kind": "priority_inversions",
        "count": len(inversions),
        "max_duration_us": round(max_inv_us, 4),
        "inversions": inversions,
    }


def analyze_cpu_utilization(
    events: Sequence[TraceEvent],
    tasks: Optional[Sequence[TaskProfile]] = None,
) -> Dict[str, Any]:
    """Compute per-CPU and per-task CPU utilization."""
    profiles = list(tasks) if tasks is not None else build_task_profiles(events)
    ordered = sorted(events, key=lambda e: e.timestamp_ns)
    total_ns = (ordered[-1].timestamp_ns - ordered[0].timestamp_ns) if len(ordered) >= 2 else 0

    cpu_busy_ns: Dict[int, int] = defaultdict(int)
    cpu_run_start: Dict[int, int] = {}
    for ev in ordered:
        etype = ev.event_type.upper()
        if etype in _RUNNING_STATES:
            if ev.cpu not in cpu_run_start:
                cpu_run_start[ev.cpu] = ev.timestamp_ns
        elif etype in ("IDLE", "THREADY", "THDEAD", "THSTOPPED", "THWAIT", "THCONDVAR", "THMUTEX", "THSEND", "THREPLY", "THSEM", "THNANOSLEEP"):
            if ev.cpu in cpu_run_start:
                cpu_busy_ns[ev.cpu] += max(0, ev.timestamp_ns - cpu_run_start.pop(ev.cpu))

    if ordered:
        last_ns = ordered[-1].timestamp_ns
        for cpu, st_ns in list(cpu_run_start.items()):
            cpu_busy_ns[cpu] += max(0, last_ns - st_ns)

    cpus = sorted({e.cpu for e in ordered}) or [0]
    has_interval_util = bool(cpu_busy_ns) and total_ns > 0
    per_cpu: List[Dict[str, Any]] = []
    for idx, cpu in enumerate(cpus):
        if has_interval_util:
            util = min(1.0, cpu_busy_ns.get(cpu, 0) / total_ns)
        elif idx == 0:
            util = min(1.0, sum(t.utilization for t in profiles))
        else:
            util = 0.0
        per_cpu.append({
            "cpu": cpu,
            "utilization": round(util, 6),
            "utilization_pct": round(util * 100.0, 2),
        })

    total_task_util = sum(t.utilization for t in profiles)
    return {
        "kind": "cpu_utilization",
        "total_task_utilization": round(total_task_util, 6),
        "total_task_utilization_pct": round(total_task_util * 100.0, 2),
        "per_cpu": per_cpu,
        "per_task": [
            {
                "tid": t.tid,
                "name": t.name,
                "utilization": t.utilization,
                "utilization_pct": round(t.utilization * 100.0, 2),
            }
            for t in profiles
        ],
    }


def analyze_ipc_blocking(events: Sequence[TraceEvent]) -> Dict[str, Any]:
    """Analyze QNX MsgSend/MsgReceive/MsgReply IPC blocking durations."""
    ordered = sorted(events, key=lambda e: e.timestamp_ns)
    send_start_ns: Dict[int, TraceEvent] = {}
    durations_us: List[float] = []
    ipc_events: List[Dict[str, Any]] = []

    for ev in ordered:
        etype = ev.event_type.upper()
        eclass = ev.event_class.upper()
        data = ev.data or {}

        if "ipc_blocking_us" in data:
            dur = float(data["ipc_blocking_us"])
            durations_us.append(dur)
            ipc_events.append({"tid": ev.tid, "name": ev.name, "duration_us": round(dur, 4)})
            continue

        if "REPLY" in etype or etype in ("THREADY", "THRUNNING"):
            if ev.tid in send_start_ns:
                start_ev = send_start_ns.pop(ev.tid)
                dur = max(0.0, (ev.timestamp_ns - start_ev.timestamp_ns) / 1000.0)
                durations_us.append(dur)
                ipc_events.append({
                    "tid": ev.tid,
                    "name": ev.name or start_ev.name,
                    "duration_us": round(dur, 4),
                })
        elif (eclass == "COMM" and ("SEND" in etype or "SND" in etype or "PULSE" in etype)) or etype.startswith(("SND_", "MSG_SEND", "THSEND")):
            send_start_ns[ev.tid] = ev

    s = sorted(durations_us)
    return {
        "kind": "ipc_blocking",
        "count": len(s),
        "mean_us": round(sum(s) / len(s), 4) if s else 0.0,
        "p95_us": round(percentile(s, 95.0), 4) if s else 0.0,
        "max_us": round(s[-1], 4) if s else 0.0,
        "total_us": round(sum(s), 4),
        "events": ipc_events[:50],
    }


def run_analysis(
    events: Sequence[TraceEvent],
    kind: str,
    tasks: Optional[Sequence[TaskProfile]] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Dispatch one of the 6 supported trace analyses."""
    norm = (kind or "").strip().lower()
    if norm == "latency_distribution":
        return analyze_latency_distribution(events, tasks=tasks, bins=int(kwargs.get("bins", 10)))
    if norm == "jitter_bounds":
        return analyze_jitter_bounds(events, tasks=tasks)
    if norm == "deadline_misses":
        return analyze_deadline_misses(events, tasks=tasks)
    if norm == "priority_inversions":
        return analyze_priority_inversions(events)
    if norm == "cpu_utilization":
        return analyze_cpu_utilization(events, tasks=tasks)
    if norm == "ipc_blocking":
        return analyze_ipc_blocking(events)
    return {
        "error": f"Unknown analysis kind: {kind}",
        "supported_kinds": list(SUPPORTED_ANALYSES),
    }
