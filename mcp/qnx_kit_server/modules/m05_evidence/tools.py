"""
MCP tool handlers for Module M5 (RT Evidence).

Provides:
  - qnx_rt_trace_ingest
  - qnx_rt_analyze
  - qnx_rt_schedulability
  - qnx_rt_budget_check
  - qnx_rt_compare
  - qnx_rt_report

Python 3.10+ stdlib only (optional PyYAML with fallback).
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

from .rtl_core.analyses import SUPPORTED_ANALYSES, run_analysis
from .rtl_core.budgets import check_budgets
from .rtl_core.ingest import build_task_profiles, build_trace_summary, parse_trace
from .rtl_core.model import TaskProfile, TraceEvent
from .rtl_core.reports import generate_html_report, generate_svg_histogram
from .rtl_core.schedulability import check_rta
from .rtl_core.statistics import compare_samples
from .timing_grade import attach_timing_grade


def _load_events(
    trace_source: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    events: Optional[Sequence[Dict[str, Any]]] = None,
    format_hint: Optional[str] = None,
) -> List[TraceEvent]:
    if events is not None:
        return parse_trace(list(events), format_hint="json")
    if trace_source is not None:
        return parse_trace(trace_source, format_hint=format_hint)
    return []


def _tasks_from_dicts(raw_tasks: Sequence[Dict[str, Any]]) -> List[TaskProfile]:
    profiles: List[TaskProfile] = []
    for i, t in enumerate(raw_tasks):
        period = float(t.get("period_us", 0.0))
        wcet = float(t.get("wcet_us", 0.0))
        util = t.get("utilization")
        if util is None:
            util = (wcet / period) if period > 0 else 0.0
        profiles.append(
            TaskProfile(
                tid=int(t.get("tid", i + 1)),
                name=str(t.get("name", f"task_{i + 1}")),
                priority=int(t.get("priority", 0)),
                period_us=period,
                wcet_us=wcet,
                jitter_us=float(t.get("jitter_us", 0.0)),
                utilization=float(util),
                misses=int(t.get("misses", 0)),
                deadline_us=float(t["deadline_us"]) if t.get("deadline_us") is not None else None,
                p95_us=float(t.get("p95_us", wcet)),
                p99_us=float(t.get("p99_us", wcet)),
            )
        )
    return profiles


def qnx_rt_trace_ingest(
    trace_source: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    events: Optional[Sequence[Dict[str, Any]]] = None,
    format_hint: Optional[str] = None,
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
) -> Dict[str, Any]:
    """Ingest QNX traceprinter text/CSV or JSON trace fixtures and summarize tasks."""
    parsed = _load_events(trace_source=trace_source, events=events, format_hint=format_hint)
    if not parsed:
        return attach_timing_grade(
            {"status": "error", "error": "No trace events could be parsed from input.", "total_events": 0},
            target=target,
            grade=timing_grade,
        )

    summary = build_trace_summary(parsed, target=target, timing_grade=timing_grade)
    payload = {
        "status": "ok",
        "summary": summary.to_dict(),
    }
    return attach_timing_grade(payload, target=target, grade=timing_grade)


def qnx_rt_capture_kev(
    kev_path: str = "/tmp/trace.kev",
    duration_s: int = 2,
    traceprinter_text: Optional[str] = None,
    ssh_host: Optional[str] = None,
    ssh_port: int = 2222,
    ssh_key: Optional[str] = None,
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
) -> Dict[str, Any]:
    """Capture a QNX `.kev` kernel trace via tracelogger+traceprinter (or ingest provided text) and summarize."""
    if traceprinter_text is not None:
        return qnx_rt_trace_ingest(trace_source=traceprinter_text, format_hint="text", target=target, timing_grade=timing_grade)

    import shlex
    import subprocess

    dur = max(1, min(int(duration_s), 30))
    safe_kev = shlex.quote(kev_path)
    remote_cmd = f"tracelogger -s {dur} -f {safe_kev} && traceprinter -f {safe_kev}"
    if ssh_host:
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", "-p", str(ssh_port)]
        if ssh_key:
            cmd.extend(["-i", ssh_key])
        cmd.extend([ssh_host, remote_cmd])
    else:
        cmd = ["traceprinter", "-f", kev_path]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=dur + 30, check=False)
        if proc.returncode != 0 or not proc.stdout.strip():
            return attach_timing_grade(
                {"status": "unavailable", "exit_code": proc.returncode, "stderr": proc.stderr.strip()},
                target=target,
                grade=timing_grade,
            )
        return qnx_rt_trace_ingest(trace_source=proc.stdout, format_hint="text", target=target, timing_grade=timing_grade)
    except OSError as exc:
        return attach_timing_grade(
            {"status": "unavailable", "error": str(exc)},
            target=target,
            grade=timing_grade,
        )


def qnx_rt_analyze(
    kind: str,
    trace_source: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    events: Optional[Sequence[Dict[str, Any]]] = None,
    format_hint: Optional[str] = None,
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
    bins: int = 10,
) -> Dict[str, Any]:
    """Run one of the 6 RT trace analyses on ingested trace events."""
    parsed = _load_events(trace_source=trace_source, events=events, format_hint=format_hint)
    if not parsed:
        return attach_timing_grade(
            {"status": "error", "error": "No trace events provided or parsed.", "supported_kinds": list(SUPPORTED_ANALYSES)},
            target=target,
            grade=timing_grade,
        )

    result = run_analysis(parsed, kind=kind, bins=bins)
    status = "error" if "error" in result else "ok"
    payload = {"status": status, **result}
    return attach_timing_grade(payload, target=target, grade=timing_grade)


def qnx_rt_schedulability(
    tasks: Optional[Sequence[Dict[str, Any]]] = None,
    trace_source: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    events: Optional[Sequence[Dict[str, Any]]] = None,
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
) -> Dict[str, Any]:
    """Run fixed-priority Response Time Analysis (RTA) on tasks or an ingested trace."""
    task_inputs: Union[List[TaskProfile], List[Dict[str, Any]]]
    if tasks is not None:
        task_inputs = list(tasks)
    else:
        parsed = _load_events(trace_source=trace_source, events=events)
        if not parsed:
            return attach_timing_grade(
                {"status": "error", "error": "Provide either tasks or trace_source/events."},
                target=target,
                grade=timing_grade,
            )
        task_inputs = build_task_profiles(parsed)

    rta = check_rta(task_inputs)
    payload = {"status": "ok", **rta}
    return attach_timing_grade(payload, target=target, grade=timing_grade)


def qnx_rt_budget_check(
    budgets_source: Union[str, Path, Dict[str, Any]],
    tasks: Optional[Sequence[Dict[str, Any]]] = None,
    trace_source: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    events: Optional[Sequence[Dict[str, Any]]] = None,
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
) -> Dict[str, Any]:
    """Check TaskProfiles against qak-budgets.yaml thresholds."""
    if tasks is not None:
        profiles = _tasks_from_dicts(tasks)
    else:
        parsed = _load_events(trace_source=trace_source, events=events)
        if not parsed:
            return attach_timing_grade(
                {"status": "error", "error": "Provide either tasks or trace_source/events."},
                target=target,
                grade=timing_grade,
            )
        profiles = build_task_profiles(parsed)

    result = check_budgets(profiles, budgets_source)
    payload = {"status": "ok", **result}
    return attach_timing_grade(payload, target=target, grade=timing_grade)


def _extract_latencies(
    samples: Optional[Sequence[float]],
    trace_source: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]],
) -> List[float]:
    if samples is not None:
        return [float(x) for x in samples]
    if trace_source is not None:
        parsed = _load_events(trace_source=trace_source)
        profiles = build_task_profiles(parsed)
        out: List[float] = []
        for p in profiles:
            out.extend(p.latencies_us if p.latencies_us else ([p.wcet_us] if p.wcet_us > 0 else []))
        return out
    return []


def qnx_rt_compare(
    baseline_samples: Optional[Sequence[float]] = None,
    candidate_samples: Optional[Sequence[float]] = None,
    baseline_trace: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    candidate_trace: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    n_boot: int = 500,
    ci: float = 0.95,
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare baseline vs. candidate latency samples using Mann-Whitney U and bootstrap CI."""
    base = _extract_latencies(baseline_samples, baseline_trace)
    cand = _extract_latencies(candidate_samples, candidate_trace)
    if not base or not cand:
        return attach_timing_grade(
            {"status": "error", "error": "Both baseline and candidate samples/traces must be non-empty."},
            target=target,
            grade=timing_grade,
        )

    cmp_res = compare_samples(base, cand, n_boot=n_boot, ci=ci)
    payload = {"status": "ok", **cmp_res}
    return attach_timing_grade(payload, target=target, grade=timing_grade)


def qnx_rt_report(
    trace_source: Optional[Union[str, Path, Dict[str, Any], List[Dict[str, Any]]]] = None,
    events: Optional[Sequence[Dict[str, Any]]] = None,
    budgets_source: Optional[Union[str, Path, Dict[str, Any]]] = None,
    include_rta: bool = True,
    include_analyses: Optional[Sequence[str]] = None,
    output_path: Optional[str] = None,
    title: str = "QNX Real-Time Evidence Report",
    target: Optional[str] = None,
    timing_grade: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate a standalone SVG histogram + HTML summary report from a trace."""
    parsed = _load_events(trace_source=trace_source, events=events)
    if not parsed:
        return attach_timing_grade(
            {"status": "error", "error": "No trace events provided or parsed."},
            target=target,
            grade=timing_grade,
        )

    summary = build_trace_summary(parsed, target=target, timing_grade=timing_grade)
    kinds = list(include_analyses) if include_analyses else list(SUPPORTED_ANALYSES)
    analyses_out = {k: run_analysis(parsed, kind=k, tasks=summary.tasks) for k in kinds}
    rta_out = check_rta(summary.tasks) if include_rta else None
    budget_out = check_budgets(summary.tasks, budgets_source) if budgets_source else None

    all_latencies: List[float] = []
    for t in summary.tasks:
        all_latencies.extend(t.latencies_us if t.latencies_us else ([t.wcet_us] if t.wcet_us > 0 else []))

    svg = generate_svg_histogram(all_latencies, title="Task Execution / Latency Distribution")
    html_report = generate_html_report(
        summary=summary,
        analyses=analyses_out,
        rta_result=rta_out,
        budget_result=budget_out,
        title=title,
    )

    if output_path:
        Path(output_path).write_text(html_report, encoding="utf-8")

    payload: Dict[str, Any] = {
        "status": "ok",
        "summary": {
            "total_events": summary.total_events,
            "duration_us": summary.duration_us,
            "task_count": len(summary.tasks),
        },
        "svg_histogram": svg,
        "html_report": html_report,
        "output_path": output_path,
    }
    return attach_timing_grade(payload, target=target, grade=timing_grade)
