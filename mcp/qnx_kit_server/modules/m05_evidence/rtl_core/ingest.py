"""
Trace ingestion for QNX traceprinter text/CSV output and JSON trace fixtures.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from ..timing_grade import classify_timing_grade
from .model import TaskProfile, TraceEvent, TraceSummary
from .statistics import percentile

_RUNNING_STATES = {"THRUNNING", "RUNNING", "EXEC_START"}
_READY_STATES = {"THREADY", "READY", "ACTIVATION", "RELEASE"}
_STOP_STATES = {
    "THWAIT",
    "THCONDVAR",
    "THMUTEX",
    "THREPLY",
    "THRECEIVE",
    "THSEND",
    "THSEM",
    "THNANOSLEEP",
    "THSIGWAITINFO",
    "THDEAD",
    "THSTOPPED",
    "THINTR",
    "EXEC_END",
    "IDLE",
}

_KV_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*([^\s,]+)")
_CLASS_TYPE_RE = re.compile(r"\b([A-Z][A-Z0-9_]{1,20})\s*:\s*([A-Z][A-Z0-9_]{1,30})\b")


def _parse_int(raw: Any, default: int = 0) -> int:
    if raw is None or raw == "":
        return default
    if isinstance(raw, int):
        return raw
    try:
        return int(str(raw).strip(), 0)
    except ValueError:
        return default


def _parse_timestamp_ns(raw: Any) -> int:
    """Convert timestamp value (int, float, hex string, or unit-suffixed string) to int ns."""
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        if 0.0 < abs(raw) < 1e6 and not raw.is_integer():
            return int(raw * 1_000_000_000)
        return int(raw)
    s = str(raw).strip()
    if not s:
        return 0
    lower = s.lower()
    if lower.startswith("0x"):
        return int(lower, 16)
    multiplier = 1
    if lower.endswith("ns"):
        s = s[:-2].strip()
        multiplier = 1
    elif lower.endswith("us"):
        s = s[:-2].strip()
        multiplier = 1_000
    elif lower.endswith("ms"):
        s = s[:-2].strip()
        multiplier = 1_000_000
    elif lower.endswith("s") and not lower.endswith(("ns", "us", "ms")):
        s = s[:-1].strip()
        multiplier = 1_000_000_000
    try:
        return int(float(s) * multiplier)
    except ValueError:
        return 0


def _event_from_dict(d: Dict[str, Any]) -> TraceEvent:
    """Normalize a raw dict into a TraceEvent."""
    if "timestamp_ns" in d:
        ts_ns = _parse_timestamp_ns(d["timestamp_ns"])
    elif "ts_ns" in d:
        ts_ns = _parse_timestamp_ns(d["ts_ns"])
    elif "time_ns" in d:
        ts_ns = _parse_timestamp_ns(d["time_ns"])
    elif "timestamp_us" in d:
        ts_ns = int(float(d["timestamp_us"]) * 1_000)
    elif "timestamp" in d:
        ts_ns = _parse_timestamp_ns(d["timestamp"])
    else:
        ts_ns = 0

    known_keys = {
        "timestamp_ns", "ts_ns", "time_ns", "timestamp_us", "timestamp",
        "cpu", "event_class", "class", "event_type", "type", "event",
        "pid", "tid", "name", "thread_name", "comm", "task", "priority", "prio", "data",
    }
    extra = {k: v for k, v in d.items() if k not in known_keys}
    data = dict(d.get("data") or {})
    data.update(extra)

    return TraceEvent(
        timestamp_ns=ts_ns,
        cpu=_parse_int(d.get("cpu"), 0),
        event_class=str(d.get("event_class") or d.get("class") or "").upper(),
        event_type=str(d.get("event_type") or d.get("type") or d.get("event") or "").upper(),
        pid=_parse_int(d.get("pid"), 0),
        tid=_parse_int(d.get("tid"), 0),
        name=str(d.get("name") or d.get("thread_name") or d.get("comm") or d.get("task") or ""),
        priority=_parse_int(d.get("priority") if d.get("priority") is not None else d.get("prio"), 0),
        data=data,
    )


def _parse_traceprinter_line(line: str) -> Optional[TraceEvent]:
    """Parse a single QNX traceprinter text line into a TraceEvent."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or stripped.startswith("//"):
        return None

    kv_pairs = _KV_RE.findall(stripped)
    kv = {k.lower(): v for k, v in kv_pairs}

    ts_raw = kv.get("t") or kv.get("time") or kv.get("ts") or kv.get("timestamp")
    if ts_raw is None:
        # Check leading numeric timestamp e.g. "123456789 ns CPU 0 ..."
        m_lead = re.match(r"^\[?(0x[0-9a-fA-F]+|\d+(?:\.\d+)?)\s*(ns|us|ms|s)?\]?", stripped)
        if m_lead:
            ts_raw = m_lead.group(1) + (m_lead.group(2) or "")
    if ts_raw is None:
        return None

    ts_ns = _parse_timestamp_ns(ts_raw)
    cpu = _parse_int(kv.get("cpu"), 0)
    pid = _parse_int(kv.get("pid"), 0)
    tid = _parse_int(kv.get("tid"), 0)
    prio = _parse_int(kv.get("prio") or kv.get("priority"), 0)
    name = kv.get("comm") or kv.get("name") or kv.get("thread") or kv.get("task") or ""

    ev_class = kv.get("class", "").upper()
    ev_type = kv.get("type", "").upper() or kv.get("event", "").upper()

    if not ev_class or not ev_type:
        for cls_cand, typ_cand in _CLASS_TYPE_RE.findall(stripped):
            if cls_cand.lower() in ("t", "cpu", "pid", "tid", "prio", "comm", "name"):
                continue
            ev_class = ev_class or cls_cand.upper()
            ev_type = ev_type or typ_cand.upper()
            break

    reserved = {"t", "time", "ts", "timestamp", "cpu", "pid", "tid", "prio", "priority", "comm", "name", "thread", "task", "class", "type", "event"}
    data: Dict[str, Any] = {}
    for k, v in kv.items():
        if k not in reserved:
            try:
                data[k] = float(v) if "." in v else int(v, 0)
            except ValueError:
                data[k] = v

    return TraceEvent(
        timestamp_ns=ts_ns,
        cpu=cpu,
        event_class=ev_class,
        event_type=ev_type,
        pid=pid,
        tid=tid,
        name=name,
        priority=prio,
        data=data,
    )


def _parse_csv_text(text: str) -> List[TraceEvent]:
    """Parse CSV trace text (with or without header) into TraceEvents."""
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        return []

    reader = csv.reader(io.StringIO("\n".join(lines)))
    rows = list(reader)
    if not rows:
        return []

    first_lower = [c.strip().lower() for c in rows[0]]
    has_header = any(
        h in first_lower
        for h in ("timestamp_ns", "ts_ns", "timestamp", "event_type", "type", "tid", "cpu")
    )

    events: List[TraceEvent] = []
    if has_header:
        headers = first_lower
        for row in rows[1:]:
            if not row:
                continue
            d = {headers[i]: row[i].strip() for i in range(min(len(headers), len(row)))}
            events.append(_event_from_dict(d))
    else:
        for row in rows:
            if len(row) < 4:
                continue
            # Positional fallback: timestamp_ns, cpu, class, type, [pid, tid, priority, name]
            d: Dict[str, Any] = {
                "timestamp_ns": row[0].strip(),
                "cpu": row[1].strip() if len(row) > 1 else 0,
                "event_class": row[2].strip() if len(row) > 2 else "",
                "event_type": row[3].strip() if len(row) > 3 else "",
                "pid": row[4].strip() if len(row) > 4 else 0,
                "tid": row[5].strip() if len(row) > 5 else 0,
                "priority": row[6].strip() if len(row) > 6 else 0,
                "name": row[7].strip() if len(row) > 7 else "",
            }
            events.append(_event_from_dict(d))
    return events


def parse_trace(
    source: Union[str, Path, Sequence[Dict[str, Any]], Dict[str, Any]],
    format_hint: Optional[str] = None,
) -> List[TraceEvent]:
    """Parse traceprinter text/CSV lines or JSON trace fixtures into ``List[TraceEvent]``.

    Args:
        source: File path, raw trace text (JSON, NDJSON, CSV, or traceprinter),
            or an already-decoded list/dict of event objects.
        format_hint: Optional ``"json"``, ``"csv"``, or ``"traceprinter"``.

    Returns:
        Chronologically sorted list of ``TraceEvent`` objects.
    """
    if isinstance(source, dict):
        raw_events = source.get("events", [])
        events = [_event_from_dict(e) for e in raw_events if isinstance(e, dict)]
        events.sort(key=lambda e: e.timestamp_ns)
        return events

    if isinstance(source, (list, tuple)):
        events = [_event_from_dict(e) for e in source if isinstance(e, dict)]
        events.sort(key=lambda e: e.timestamp_ns)
        return events

    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8", errors="replace")
    else:
        s = str(source)
        # Check if it looks like a file path on disk (avoid stat on long multi-line strings)
        if "\n" not in s and len(s) < 512:
            p = Path(s)
            if p.is_file():
                text = p.read_text(encoding="utf-8", errors="replace")
            else:
                text = s
        else:
            text = s

    stripped = text.strip()
    if not stripped:
        return []

    hint = (format_hint or "").strip().lower()

    # 1. JSON / NDJSON
    if hint == "json" or stripped.startswith("{") or stripped.startswith("["):
        try:
            decoded = json.loads(stripped)
            return parse_trace(decoded, format_hint=hint)
        except json.JSONDecodeError:
            # Try NDJSON (one JSON object per line)
            nd_events: List[TraceEvent] = []
            for ln in stripped.splitlines():
                ln_s = ln.strip()
                if not ln_s:
                    continue
                try:
                    obj = json.loads(ln_s)
                    if isinstance(obj, dict):
                        nd_events.append(_event_from_dict(obj))
                except json.JSONDecodeError:
                    pass
            if nd_events:
                nd_events.sort(key=lambda e: e.timestamp_ns)
                return nd_events

    # 2. CSV
    if hint == "csv" or (
        "," in stripped.splitlines()[0]
        and "t:" not in stripped.splitlines()[0].lower()
    ):
        csv_events = _parse_csv_text(stripped)
        if csv_events:
            csv_events.sort(key=lambda e: e.timestamp_ns)
            return csv_events

    # 3. traceprinter text lines
    tp_events: List[TraceEvent] = []
    for ln in stripped.splitlines():
        ev = _parse_traceprinter_line(ln)
        if ev is not None:
            tp_events.append(ev)
    tp_events.sort(key=lambda e: e.timestamp_ns)
    return tp_events


def build_task_profiles(events: Sequence[TraceEvent]) -> List[TaskProfile]:
    """Derive per-task ``TaskProfile`` objects from a sequence of ``TraceEvent``s."""
    if not events:
        return []

    ordered = sorted(events, key=lambda e: e.timestamp_ns)
    start_ns = ordered[0].timestamp_ns
    end_ns = ordered[-1].timestamp_ns
    total_duration_us = max((end_ns - start_ns) / 1000.0, 1.0)

    # Track per-tid state
    task_meta: Dict[int, Dict[str, Any]] = {}
    run_start_ns: Dict[int, int] = {}
    release_times_ns: Dict[int, List[int]] = defaultdict(list)
    exec_samples_us: Dict[int, List[float]] = defaultdict(list)
    explicit_periods_us: Dict[int, List[float]] = defaultdict(list)
    explicit_deadlines_us: Dict[int, float] = {}
    explicit_wcet_us: Dict[int, float] = {}
    explicit_jitter_us: Dict[int, float] = {}
    misses_count: Dict[int, int] = defaultdict(int)

    for ev in ordered:
        tid = ev.tid if ev.tid else ev.pid
        if tid == 0 and not ev.name:
            continue

        meta = task_meta.setdefault(tid, {"name": f"tid_{tid}", "priority": 0})
        if ev.name:
            meta["name"] = ev.name
        if ev.priority > 0:
            meta["priority"] = ev.priority

        etype = ev.event_type.upper()
        data = ev.data or {}

        # Explicit synthetic / structured metrics
        for key in ("duration_us", "exec_us", "latency_us"):
            if key in data and data[key] is not None:
                try:
                    exec_samples_us[tid].append(float(data[key]))
                except (TypeError, ValueError):
                    pass
        if "period_us" in data and data["period_us"] is not None:
            try:
                explicit_periods_us[tid].append(float(data["period_us"]))
            except (TypeError, ValueError):
                pass
        if "deadline_us" in data and data["deadline_us"] is not None:
            try:
                explicit_deadlines_us[tid] = float(data["deadline_us"])
            except (TypeError, ValueError):
                pass
        if "wcet_us" in data and data["wcet_us"] is not None:
            try:
                explicit_wcet_us[tid] = float(data["wcet_us"])
            except (TypeError, ValueError):
                pass
        if "jitter_us" in data and data["jitter_us"] is not None:
            try:
                explicit_jitter_us[tid] = float(data["jitter_us"])
            except (TypeError, ValueError):
                pass

        if etype in ("DEADLINE_MISS", "MISS") or data.get("miss") or data.get("deadline_miss"):
            misses_count[tid] += int(data.get("misses", 1) if isinstance(data.get("misses"), int) else 1)

        if etype in _READY_STATES:
            if tid in run_start_ns:
                dur_us = max(0.0, (ev.timestamp_ns - run_start_ns.pop(tid)) / 1000.0)
                if dur_us > 0.0:
                    exec_samples_us[tid].append(dur_us)
            release_times_ns[tid].append(ev.timestamp_ns)
        elif etype in _RUNNING_STATES:
            if tid not in run_start_ns:
                run_start_ns[tid] = ev.timestamp_ns
                if not release_times_ns[tid] or (ev.timestamp_ns - release_times_ns[tid][-1]) > 0:
                    # Record activation if no explicit THREADY preceded it
                    if not release_times_ns[tid]:
                        release_times_ns[tid].append(ev.timestamp_ns)
        elif etype in _STOP_STATES:
            if tid in run_start_ns:
                dur_us = max(0.0, (ev.timestamp_ns - run_start_ns.pop(tid)) / 1000.0)
                if dur_us > 0.0:
                    exec_samples_us[tid].append(dur_us)

    profiles: List[TaskProfile] = []
    for tid, meta in sorted(task_meta.items(), key=lambda kv: (-kv[1]["priority"], kv[0])):
        samples = sorted(exec_samples_us.get(tid, []))
        wcet_us = explicit_wcet_us.get(tid, samples[-1] if samples else 0.0)
        mean_us = (sum(samples) / len(samples)) if samples else wcet_us
        min_us = samples[0] if samples else wcet_us
        p50_us = percentile(samples, 50.0) if samples else wcet_us
        p95_us = percentile(samples, 95.0) if samples else wcet_us
        p99_us = percentile(samples, 99.0) if samples else wcet_us

        # Period estimation
        if explicit_periods_us.get(tid):
            period_us = sum(explicit_periods_us[tid]) / len(explicit_periods_us[tid])
        elif len(release_times_ns[tid]) >= 2:
            rel = release_times_ns[tid]
            deltas = [(rel[i] - rel[i - 1]) / 1000.0 for i in range(1, len(rel)) if rel[i] > rel[i - 1]]
            period_us = (sum(deltas) / len(deltas)) if deltas else total_duration_us
        else:
            period_us = total_duration_us

        # Jitter estimation (max deviation from mean inter-release or exec spread)
        if tid in explicit_jitter_us:
            jitter_us = explicit_jitter_us[tid]
        elif len(release_times_ns[tid]) >= 3:
            rel = release_times_ns[tid]
            deltas = [(rel[i] - rel[i - 1]) / 1000.0 for i in range(1, len(rel)) if rel[i] > rel[i - 1]]
            if deltas:
                mean_p = sum(deltas) / len(deltas)
                jitter_us = max(abs(d - mean_p) for d in deltas)
            else:
                jitter_us = 0.0
        elif len(samples) >= 2:
            jitter_us = samples[-1] - samples[0]
        else:
            jitter_us = 0.0

        # Utilization
        if samples and total_duration_us > 0 and len(samples) > 1:
            utilization = sum(samples) / total_duration_us
        elif period_us > 0:
            utilization = wcet_us / period_us
        else:
            utilization = 0.0

        profiles.append(
            TaskProfile(
                tid=tid,
                name=meta["name"],
                priority=meta["priority"],
                period_us=round(period_us, 4),
                wcet_us=round(wcet_us, 4),
                jitter_us=round(jitter_us, 4),
                utilization=round(min(1.0, max(0.0, utilization)), 6),
                misses=misses_count.get(tid, 0),
                deadline_us=explicit_deadlines_us.get(tid),
                mean_exec_us=round(mean_us, 4),
                min_exec_us=round(min_us, 4),
                p50_us=round(p50_us, 4),
                p95_us=round(p95_us, 4),
                p99_us=round(p99_us, 4),
                sample_count=len(samples),
                latencies_us=samples,
            )
        )

    return profiles


def build_trace_summary(
    events: Sequence[TraceEvent],
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
) -> TraceSummary:
    """Build a ``TraceSummary`` with timing grade classification and task profiles."""
    ordered = sorted(events, key=lambda e: e.timestamp_ns)
    start_ns = ordered[0].timestamp_ns if ordered else 0
    end_ns = ordered[-1].timestamp_ns if ordered else 0
    duration_us = max(0.0, (end_ns - start_ns) / 1000.0)
    cpus = sorted({e.cpu for e in ordered})
    event_counts: Dict[str, int] = defaultdict(int)
    for e in ordered:
        key = f"{e.event_class}:{e.event_type}" if e.event_class else (e.event_type or "UNKNOWN")
        event_counts[key] += 1

    grade_info = classify_timing_grade(target=target, grade=timing_grade)
    tasks = build_task_profiles(ordered)

    return TraceSummary(
        total_events=len(ordered),
        duration_us=round(duration_us, 4),
        start_ns=start_ns,
        end_ns=end_ns,
        cpus=cpus,
        tasks=tasks,
        timing_grade=grade_info["grade"],
        timing_caveat=grade_info["timing_caveat"],
        event_counts=dict(event_counts),
    )
