"""
Live QNX VM Real-Time Evidence, Ledger, and Attestation Runner.

Connects from WSL2 to a live QNX 8.0 target over SSH, captures ``pidin``
process/thread introspection, executes ``/tmp/detinfer`` and ``/tmp/tollgated``
demos, converts measured latencies into trace events, runs M5 RT analyses and
HTML/SVG report generation, appends to ``~/.qnx_kit/ledger.jsonl`` via
``qak ledger add``, verifies the hash chain, and generates ``qak attest``.

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

BENCH_DIR = Path(__file__).resolve().parent
KIT_ROOT = BENCH_DIR.parent
MCP_DIR = KIT_ROOT / "mcp"
CLI_DIR = KIT_ROOT / "cli"
REPO_ROOT = KIT_ROOT.parent

for _p in (str(MCP_DIR), str(CLI_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from qnx_kit_server.modules.m05_evidence.rtl_core.analyses import SUPPORTED_ANALYSES  # noqa: E402
from qnx_kit_server.modules.m05_evidence.timing_grade import GRADE_C_CAVEAT  # noqa: E402
from qnx_kit_server.modules.m05_evidence.tools import (  # noqa: E402
    qnx_rt_analyze,
    qnx_rt_report,
    qnx_rt_schedulability,
    qnx_rt_trace_ingest,
)
from qnx_kit_server.modules.m06_introspect.tools import qnx_pidin_parse  # noqa: E402

_DETINFER_STEP_RE = re.compile(
    r"step=(\d+)\s+ok=(\S+)\s+out=\[([^\]]*)\]\s+arena_used=(\S+)\s+latency_us=([\d.]+)"
)
_TOLLGATED_LINE_RE = re.compile(
    r"\[tollgated\]\s+(\S+)\s+\|\s+verdict=(\S+)\s+\|\s+tier=(\S+)\s+\|"
    r"\s+latency_us=([\d.]+)\s+\|\s+timed_out=(\S+)\s+\|\s+escalated=(\S+)\s+\|\s+reason=(\S+)"
)


def _run_ssh(
    remote_cmd: str,
    host: str = "127.0.0.1",
    port: int = 2222,
    user: str = "qnxuser",
    key_path: str = "~/.ssh/qnx-target",
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    """Execute a command on the live QNX VM via SSH."""
    resolved_key = str(Path(key_path).expanduser())
    cmd = [
        "ssh",
        "-i",
        resolved_key,
        "-p",
        str(port),
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "ConnectTimeout=10",
        f"{user}@{host}",
        remote_cmd,
    ]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _run_qak(args: Sequence[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    """Invoke `python3 -m qak <args>` with CLI_DIR on PYTHONPATH."""
    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{CLI_DIR}:{existing_pp}" if existing_pp else str(CLI_DIR)
    return subprocess.run(
        [sys.executable, "-m", "qak", *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def parse_detinfer_latencies(output: str) -> List[Dict[str, Any]]:
    """Extract per-step latency samples from `/tmp/detinfer --demo` output."""
    samples: List[Dict[str, Any]] = []
    for line in output.splitlines():
        m = _DETINFER_STEP_RE.search(line)
        if not m:
            continue
        samples.append(
            {
                "step": int(m.group(1)),
                "ok": m.group(2).lower() == "true",
                "output": m.group(3),
                "arena_used": m.group(4),
                "latency_us": float(m.group(5)),
            }
        )
    return samples


def parse_tollgated_latencies(output: str) -> List[Dict[str, Any]]:
    """Extract per-decision latency samples from `/tmp/tollgated --demo` output."""
    samples: List[Dict[str, Any]] = []
    for line in output.splitlines():
        m = _TOLLGATED_LINE_RE.search(line)
        if not m:
            continue
        samples.append(
            {
                "case": m.group(1),
                "verdict": m.group(2),
                "tier": m.group(3),
                "latency_us": float(m.group(4)),
                "timed_out": m.group(5).lower() == "true",
                "escalated": m.group(6).lower() == "true",
                "reason": m.group(7),
            }
        )
    return samples


def build_trace_events(
    detinfer_samples: Sequence[Dict[str, Any]],
    tollgated_samples: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Convert live detinfer and tollgated latencies into M5 TraceEvent dicts."""
    events: List[Dict[str, Any]] = []
    cursor_ns = 1_000_000

    # detinfer: periodic 10 ms (10,000 us), deadline 5,000 us, priority 20
    det_period_ns = 10_000_000
    for idx, sample in enumerate(detinfer_samples):
        rel_ns = cursor_ns + idx * det_period_ns
        dur_ns = max(1_000, int(round(sample["latency_us"] * 1_000)))
        common = {
            "cpu": 0,
            "pid": 1001,
            "tid": 1,
            "name": "detinfer",
            "priority": 20,
            "period_us": 10_000.0,
            "deadline_us": 5_000.0,
        }
        events.append({**common, "timestamp_ns": rel_ns, "event_class": "THREAD", "event_type": "THREADY"})
        events.append({**common, "timestamp_ns": rel_ns + 500, "event_class": "THREAD", "event_type": "THRUNNING"})
        events.append(
            {
                **common,
                "timestamp_ns": rel_ns + 500 + dur_ns,
                "event_class": "THREAD",
                "event_type": "THWAIT",
                "step": sample["step"],
            }
        )

    # tollgated: periodic 5 ms (5,000 us), deadline 1,000 us, priority 24
    tg_base_ns = cursor_ns + max(len(detinfer_samples), 1) * det_period_ns + 5_000_000
    tg_period_ns = 5_000_000
    for idx, sample in enumerate(tollgated_samples):
        rel_ns = tg_base_ns + idx * tg_period_ns
        dur_ns = max(1_000, int(round(sample["latency_us"] * 1_000)))
        common = {
            "cpu": 0,
            "pid": 1002,
            "tid": 2,
            "name": "tollgated",
            "priority": 24,
            "period_us": 5_000.0,
            "deadline_us": 1_000.0,
        }
        events.append({**common, "timestamp_ns": rel_ns, "event_class": "THREAD", "event_type": "THREADY"})
        events.append({**common, "timestamp_ns": rel_ns + 200, "event_class": "THREAD", "event_type": "THRUNNING"})
        events.append(
            {
                **common,
                "timestamp_ns": rel_ns + 200 + dur_ns,
                "event_class": "THREAD",
                "event_type": "THWAIT",
                "case": sample["case"],
                "verdict": sample["verdict"],
            }
        )
        if sample.get("timed_out"):
            events.append(
                {
                    **common,
                    "timestamp_ns": rel_ns + 200 + dur_ns + 100,
                    "event_class": "SYSTEM",
                    "event_type": "DEADLINE_MISS",
                    "case": sample["case"],
                }
            )

    events.sort(key=lambda e: e["timestamp_ns"])
    return events


def run_live_evidence(
    host: str = "127.0.0.1",
    port: int = 2222,
    user: str = "qnxuser",
    key_path: str = "~/.ssh/qnx-target",
    report_path: Optional[Path] = None,
    ledger_path: Optional[Path] = None,
    attest_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute the full live QNX VM RT evidence, ledger, and attestation pipeline."""
    out_report = (
        Path(report_path).expanduser()
        if report_path
        else Path.home() / ".qnx_kit" / "reports" / "qnx_rt_report.html"
    )
    out_report.parent.mkdir(parents=True, exist_ok=True)

    out_attest = (
        Path(attest_path).expanduser()
        if attest_path
        else Path.home() / ".qnx_kit" / "reports" / "qnx_attestation.json"
    )
    out_attest.parent.mkdir(parents=True, exist_ok=True)

    # 1. Live pidin introspection
    pidin_proc = _run_ssh("pidin", host=host, port=port, user=user, key_path=key_path)
    if pidin_proc.returncode != 0:
        raise RuntimeError(f"SSH pidin failed (rc={pidin_proc.returncode}): {pidin_proc.stderr.strip()}")
    pidin_res = qnx_pidin_parse(pidin_proc.stdout)

    # 2. Run detinfer and tollgated demos on live QNX VM
    det_proc = _run_ssh(
        "/tmp/detinfer --model /tmp/risk_model.onnx --demo",
        host=host,
        port=port,
        user=user,
        key_path=key_path,
        timeout=45,
    )
    if det_proc.returncode != 0:
        raise RuntimeError(f"detinfer --demo failed (rc={det_proc.returncode}): {det_proc.stderr.strip()}")

    tg_proc = _run_ssh(
        "/tmp/tollgated --demo",
        host=host,
        port=port,
        user=user,
        key_path=key_path,
        timeout=30,
    )
    if tg_proc.returncode != 0:
        raise RuntimeError(f"tollgated --demo failed (rc={tg_proc.returncode}): {tg_proc.stderr.strip()}")

    det_samples = parse_detinfer_latencies(det_proc.stdout + "\n" + det_proc.stderr)
    tg_samples = parse_tollgated_latencies(tg_proc.stdout + "\n" + tg_proc.stderr)
    if not det_samples:
        raise RuntimeError("No latency samples parsed from /tmp/detinfer --demo output.")
    if not tg_samples:
        raise RuntimeError("No latency samples parsed from /tmp/tollgated --demo output.")

    trace_events = build_trace_events(det_samples, tg_samples)

    ingest_res = qnx_rt_trace_ingest(events=trace_events, target="qemu-x86_64", timing_grade="C")
    analyses_res = {
        kind: qnx_rt_analyze(kind=kind, events=trace_events, target="qemu-x86_64", timing_grade="C")
        for kind in SUPPORTED_ANALYSES
    }
    sched_res = qnx_rt_schedulability(events=trace_events, target="qemu-x86_64", timing_grade="C")
    report_res = qnx_rt_report(
        events=trace_events,
        output_path=str(out_report),
        title="Live QNX 8.0 VM RT Evidence Report (QEMU TCG)",
        target="qemu-x86_64",
        timing_grade="C",
    )

    # 3. Append to ledger via `qak ledger add` + `qak ledger verify` + `qak attest`
    ledger_extra = ["--ledger-path", str(ledger_path)] if ledger_path else []
    summary_text = (
        f"Live QNX VM RT evidence: {pidin_res['process_count']} procs/"
        f"{pidin_res['thread_count']} threads, "
        f"{len(det_samples)} detinfer + {len(tg_samples)} tollgated samples, "
        f"schedulable={sched_res.get('schedulable')}"
    )
    add_proc = _run_qak(
        [
            "ledger",
            "add",
            "--kind",
            "rt_evidence",
            "--summary",
            summary_text,
            "--artifact",
            str(out_report),
            "--meta",
            "target=qemu-x86_64",
            "--meta",
            "timing_grade=C",
            "--meta",
            f"timing_caveat={GRADE_C_CAVEAT}",
            "--meta",
            f"pidin_processes={pidin_res['process_count']}",
            "--meta",
            f"pidin_threads={pidin_res['thread_count']}",
            "--json",
            *ledger_extra,
        ]
    )
    if add_proc.returncode != 0:
        raise RuntimeError(f"qak ledger add failed: {add_proc.stderr.strip()}")
    ledger_entry = json.loads(add_proc.stdout)

    verify_proc = _run_qak(["ledger", "verify", "--json", *ledger_extra])
    if verify_proc.returncode != 0:
        raise RuntimeError(f"qak ledger verify failed: {verify_proc.stderr.strip()}")
    ledger_verify = json.loads(verify_proc.stdout)

    attest_proc = _run_qak(
        [
            "attest",
            "--project-dir",
            str(REPO_ROOT),
            "--subject",
            "live-qnx-vm-rt-evidence",
            "--artifact",
            str(out_report),
            "--output",
            str(out_attest),
            "--record",
            *ledger_extra,
        ]
    )
    if attest_proc.returncode != 0:
        raise RuntimeError(f"qak attest failed: {attest_proc.stderr.strip()}")
    attest_doc = json.loads(out_attest.read_text(encoding="utf-8"))

    # Re-verify after attest --record appended the attest entry
    verify_after = _run_qak(["ledger", "verify", "--json", *ledger_extra])
    if verify_after.returncode == 0:
        ledger_verify = json.loads(verify_after.stdout)

    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": f"{user}@{host}:{port}",
        "timing_grade": "C",
        "timing_caveat": GRADE_C_CAVEAT,
        "pidin": {
            "process_count": pidin_res["process_count"],
            "thread_count": pidin_res["thread_count"],
            "warnings": pidin_res["warnings"],
        },
        "detinfer_samples": det_samples,
        "tollgated_samples": tg_samples,
        "trace_ingest": {
            "total_events": ingest_res["summary"]["total_events"],
            "task_count": len(ingest_res["summary"]["tasks"]),
            "timing_caveat": ingest_res.get("timing_caveat"),
        },
        "analyses": {
            k: {"status": v.get("status"), "timing_caveat": v.get("timing_caveat")}
            for k, v in analyses_res.items()
        },
        "schedulability": {
            "schedulable": sched_res.get("schedulable"),
            "total_utilization": sched_res.get("total_utilization"),
            "timing_caveat": sched_res.get("timing_caveat"),
        },
        "report_path": report_res.get("output_path"),
        "ledger_entry_seq": ledger_entry.get("seq"),
        "ledger_verify": ledger_verify,
        "attestation": {
            "path": str(out_attest),
            "attestation_hash": attest_doc.get("attestation_hash"),
            "subject": attest_doc.get("subject"),
            "ledger_count": attest_doc.get("ledger", {}).get("count"),
            "ledger_valid": attest_doc.get("ledger", {}).get("valid"),
        },
    }


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for live QNX VM RT evidence runner."""
    parser = argparse.ArgumentParser(
        description="Run live QNX VM RT evidence, ledger, and attestation pipeline."
    )
    parser.add_argument("--host", default="127.0.0.1", help="QNX VM SSH host")
    parser.add_argument("--port", type=int, default=2222, help="QNX VM SSH port")
    parser.add_argument("--user", default="qnxuser", help="QNX VM SSH user")
    parser.add_argument("--key", default="~/.ssh/qnx-target", help="SSH private key path")
    parser.add_argument("--report-path", type=Path, default=None, help="Output HTML report path")
    parser.add_argument("--ledger-path", type=Path, default=None, help="Override ledger JSONL path")
    parser.add_argument("--attest-path", type=Path, default=None, help="Output attestation JSON path")
    parser.add_argument("--json", action="store_true", help="Print full JSON result")

    args = parser.parse_args(argv)
    try:
        result = run_live_evidence(
            host=args.host,
            port=args.port,
            user=args.user,
            key_path=args.key,
            report_path=args.report_path,
            ledger_path=args.ledger_path,
            attest_path=args.attest_path,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[live_evidence] ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("=== Live QNX VM RT Evidence Summary ===")
        print(f"Target       : {result['target']}")
        print(f"Timing Grade : Grade {result['timing_grade']} ({result['timing_caveat']})")
        print(
            f"pidin        : {result['pidin']['process_count']} processes, "
            f"{result['pidin']['thread_count']} threads"
        )
        print(
            f"Demos        : detinfer={len(result['detinfer_samples'])} steps, "
            f"tollgated={len(result['tollgated_samples'])} decisions"
        )
        print(
            f"Trace/RTA    : {result['trace_ingest']['total_events']} events, "
            f"schedulable={result['schedulability']['schedulable']} "
            f"(U={result['schedulability']['total_utilization']})"
        )
        print(f"RT Report    : {result['report_path']}")
        print(
            f"Ledger       : valid={result['ledger_verify']['valid']}, "
            f"count={result['ledger_verify']['count']}, "
            f"head={str(result['ledger_verify']['head_hash'])[:12]}"
        )
        print(
            f"Attestation  : {result['attestation']['path']} "
            f"(hash={str(result['attestation']['attestation_hash'])[:16]}...)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
