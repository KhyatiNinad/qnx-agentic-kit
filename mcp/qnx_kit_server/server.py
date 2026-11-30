"""qnx-kit: Model Context Protocol (MCP) server for QNX 8.0 real-time development.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Callable, Dict, List

# Ensure parent, mcp, and cli directories are in sys.path
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
MCP_DIR = os.path.join(BASE_DIR, "mcp")
CLI_DIR = os.path.join(BASE_DIR, "cli")
for _p in (BASE_DIR, MCP_DIR, CLI_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from qak.doctor import run_doctor
except ImportError:
    from cli.qak.doctor import run_doctor

try:
    from .job_manager import job_cancel, job_status
    from .modules.m01_docs import (
        qnx_api_lookup,
        qnx_docs_fetch,
        qnx_docs_search,
        qnx_explain_error,
        qnx_utility_usage,
    )
    from .modules.m03_lint import (
        qnx_rt_lint,
        qnx_rt_lint_explain,
    )
    from .modules.m04_build_run import (
        qnx_build,
        qnx_deploy_run,
        qnx_get_crash,
        qnx_logs,
        qnx_target_down,
        qnx_target_status,
        qnx_target_up,
    )
    from .modules.m05_evidence import (
        qnx_rt_analyze,
        qnx_rt_budget_check,
        qnx_rt_compare,
        qnx_rt_report,
        qnx_rt_schedulability,
        qnx_rt_trace_ingest,
    )
    from .modules.m02_scaffold import (
        qnx_scaffold_project,
        qnx_scaffold_resmgr,
    )
    from .modules.m06_introspect import (
        qnx_hogs_top,
        qnx_pidin_parse,
        qnx_slay_check,
    )
    from .modules.m07_ports import (
        qnx_port_audit,
        qnx_port_patch_check,
    )
    from .modules.m08_image_sec import (
        qnx_ifs_audit,
        qnx_secpol_check,
    )
    from .modules.m09_inference import (
        qnx_infer_benchmark,
        qnx_ort_worker_check,
    )
    from .modules.m10_sim import (
        qnx_sim_bridge_status,
        qnx_sim_step,
    )
    from .modules.m11_assurance import (
        qnx_assurance_case,
        qnx_ci_gate_eval,
    )
    from .modules.m12_server_quality import (
        qnx_mcp_health,
        qnx_tool_audit,
    )
except ImportError:
    from mcp.qnx_kit_server.job_manager import job_cancel, job_status
    from mcp.qnx_kit_server.modules.m01_docs import (
        qnx_api_lookup,
        qnx_docs_fetch,
        qnx_docs_search,
        qnx_explain_error,
        qnx_utility_usage,
    )
    from mcp.qnx_kit_server.modules.m03_lint import (
        qnx_rt_lint,
        qnx_rt_lint_explain,
    )
    from mcp.qnx_kit_server.modules.m04_build_run import (
        qnx_build,
        qnx_deploy_run,
        qnx_get_crash,
        qnx_logs,
        qnx_target_down,
        qnx_target_status,
        qnx_target_up,
    )
    from mcp.qnx_kit_server.modules.m05_evidence import (
        qnx_rt_analyze,
        qnx_rt_budget_check,
        qnx_rt_compare,
        qnx_rt_report,
        qnx_rt_schedulability,
        qnx_rt_trace_ingest,
    )
    from mcp.qnx_kit_server.modules.m02_scaffold import (
        qnx_scaffold_project,
        qnx_scaffold_resmgr,
    )
    from mcp.qnx_kit_server.modules.m06_introspect import (
        qnx_hogs_top,
        qnx_pidin_parse,
        qnx_slay_check,
    )
    from mcp.qnx_kit_server.modules.m07_ports import (
        qnx_port_audit,
        qnx_port_patch_check,
    )
    from mcp.qnx_kit_server.modules.m08_image_sec import (
        qnx_ifs_audit,
        qnx_secpol_check,
    )
    from mcp.qnx_kit_server.modules.m09_inference import (
        qnx_infer_benchmark,
        qnx_ort_worker_check,
    )
    from mcp.qnx_kit_server.modules.m10_sim import (
        qnx_sim_bridge_status,
        qnx_sim_step,
    )
    from mcp.qnx_kit_server.modules.m11_assurance import (
        qnx_assurance_case,
        qnx_ci_gate_eval,
    )
    from mcp.qnx_kit_server.modules.m12_server_quality import (
        qnx_mcp_health,
        qnx_tool_audit,
    )

SERVER_INFO = {
    "name": "qnx-kit",
    "version": "0.1.0",
}


def _schema(properties: Dict[str, Any], required: List[str] | None = None) -> Dict[str, Any]:
    s: Dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        s["required"] = required
    return s


def _tool(name: str, description: str, properties: Dict[str, Any], required: List[str] | None = None) -> Dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": _schema(properties, required),
    }


AVAILABLE_TOOLS: List[Dict[str, Any]] = [
    # Core (2)
    _tool(
        "qnx_env_check",
        "Checks the QNX SDP 8.0 environment, qcc compiler, QEMU, KVM, and system tools with diagnostic fix hints.",
        {
            "brief": {
                "type": "boolean",
                "description": "If true, returns a compact single-line status.",
                "default": False,
            }
        },
    ),
    _tool(
        "qnx_version",
        "Returns version metadata for qnx-agentic-kit and its host environment.",
        {},
    ),
    # M1: Docs Grounding (5)
    _tool(
        "qnx_docs_search",
        "Search QNX 8.0 documentation titles and excerpts.",
        {
            "query": {"type": "string", "description": "Free-text search query."},
            "area": {"type": "string", "description": "Optional documentation area key."},
        },
        required=["query"],
    ),
    _tool(
        "qnx_api_lookup",
        "Look up a QNX 8.0 API symbol (header, signature, semantics, thread/async safety, source URL).",
        {"symbol": {"type": "string", "description": "Exact API symbol name, e.g. MsgSend."}},
        required=["symbol"],
    ),
    _tool(
        "qnx_docs_fetch",
        "Fetch a QNX 8.0 documentation page and return trimmed signature, params, errors, and notes.",
        {"url": {"type": "string", "description": "Fully-qualified qnx.com documentation URL."}},
        required=["url"],
    ),
    _tool(
        "qnx_explain_error",
        "Explain a QNX errno, signal name, or slog2 log snippet with QNX-specific causes and next steps.",
        {"errno_or_signal_or_log": {"type": "string", "description": "Errno, signal, or log line."}},
        required=["errno_or_signal_or_log"],
    ),
    _tool(
        "qnx_utility_usage",
        "Return usage information for a QNX utility via `use <name>` or doc page fallback.",
        {"name": {"type": "string", "description": "QNX utility name, e.g. pidin, tracelogger."}},
        required=["name"],
    ),
    # M3: Real-Time Lint (2)
    _tool(
        "qnx_rt_lint",
        "Run the QNX 8.0 real-time lint engine (R01-R09) on C/C++ source code or a file.",
        {
            "source_code": {"type": "string", "description": "Raw C/C++ source text."},
            "file_path": {"type": "string", "description": "Path to a C/C++ file on disk."},
            "changed_only": {"type": "boolean", "description": "Filter findings to git diff lines.", "default": False},
        },
    ),
    _tool(
        "qnx_rt_lint_explain",
        "Return detailed explanation, bad/good examples, fix, and docs link for a lint rule ID (R01-R09).",
        {"rule_id": {"type": "string", "description": "Rule identifier, e.g. R01."}},
        required=["rule_id"],
    ),
    # M4: Build & Run (7)
    _tool(
        "qnx_target_up",
        "Start the QNX target (QEMU or offline Replay driver).",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu' or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "image_dir": {"type": "string", "description": "Optional directory with QNX IFS image."},
            "fixture_dir": {"type": "string", "description": "Optional fixture directory for replay driver."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
    ),
    _tool(
        "qnx_target_down",
        "Stop the QNX target.",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu' or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
    ),
    _tool(
        "qnx_target_status",
        "Query QNX target running status.",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu' or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
    ),
    _tool(
        "qnx_build",
        "Build or clean a QNX C/C++ project.",
        {
            "project_dir": {"type": "string", "description": "Path to project root."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "mode": {"type": "string", "description": "Build mode (debug/release).", "default": "debug"},
            "clean": {"type": "boolean", "description": "Clean instead of building.", "default": False},
        },
        required=["project_dir"],
    ),
    _tool(
        "qnx_deploy_run",
        "Deploy a built artifact to the QNX target and optionally execute a command.",
        {
            "local_path": {"type": "string", "description": "Local binary/file path."},
            "remote_path": {"type": "string", "description": "Destination path on target."},
            "cmd": {"type": "string", "description": "Command to execute on target."},
            "timeout_s": {"type": "integer", "description": "Execution timeout in seconds.", "default": 30},
            "driver": {"type": "string", "description": "Target driver ('qemu' or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "fixture_dir": {"type": "string", "description": "Optional replay fixture directory."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
        required=["local_path", "remote_path"],
    ),
    _tool(
        "qnx_get_crash",
        "Retrieve crash/core dump information from the QNX target.",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu' or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "fixture_dir": {"type": "string", "description": "Optional replay fixture directory."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
    ),
    _tool(
        "qnx_logs",
        "Fetch slog2/system logs from the QNX target.",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu' or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "fixture_dir": {"type": "string", "description": "Optional replay fixture directory."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
    ),
    # M5: Real-Time Evidence (6)
    _tool(
        "qnx_rt_trace_ingest",
        "Ingest QNX traceprinter text/CSV or JSON trace fixtures and summarize tasks.",
        {
            "trace_source": {"type": "string", "description": "Path to trace file or raw trace string."},
            "events": {"type": "array", "description": "List of trace event objects."},
            "format_hint": {"type": "string", "description": "Optional format hint (text, csv, json)."},
            "target": {"type": "string", "description": "Target identifier (e.g. qemu, hardware)."},
            "timing_grade": {"type": "string", "description": "Timing grade override (A, B, C)."},
        },
    ),
    _tool(
        "qnx_rt_analyze",
        "Run one of the 6 RT trace analyses on ingested trace events.",
        {
            "kind": {
                "type": "string",
                "enum": [
                    "latency_distribution",
                    "jitter_bounds",
                    "deadline_misses",
                    "priority_inversions",
                    "cpu_utilization",
                    "ipc_blocking",
                ],
                "description": "Analysis kind.",
            },
            "trace_source": {"type": "string", "description": "Path to trace file or raw trace string."},
            "events": {"type": "array", "description": "List of trace event objects."},
            "format_hint": {"type": "string", "description": "Optional format hint."},
            "target": {"type": "string", "description": "Target identifier."},
            "timing_grade": {"type": "string", "description": "Timing grade override."},
            "bins": {"type": "integer", "description": "Histogram bin count.", "default": 10},
        },
        required=["kind"],
    ),
    _tool(
        "qnx_rt_schedulability",
        "Run fixed-priority Response Time Analysis (RTA) on tasks or an ingested trace.",
        {
            "tasks": {"type": "array", "description": "List of task dicts with period_us, wcet_us, priority."},
            "trace_source": {"type": "string", "description": "Path to trace file or raw trace string."},
            "events": {"type": "array", "description": "List of trace event objects."},
            "target": {"type": "string", "description": "Target identifier."},
            "timing_grade": {"type": "string", "description": "Timing grade override."},
        },
    ),
    _tool(
        "qnx_rt_budget_check",
        "Check TaskProfiles against qak-budgets.yaml thresholds.",
        {
            "budgets_source": {"description": "Path to qak-budgets.yaml or budget dict."},
            "tasks": {"type": "array", "description": "List of task dicts."},
            "trace_source": {"type": "string", "description": "Path to trace file or raw trace string."},
            "events": {"type": "array", "description": "List of trace event objects."},
            "target": {"type": "string", "description": "Target identifier."},
            "timing_grade": {"type": "string", "description": "Timing grade override."},
        },
        required=["budgets_source"],
    ),
    _tool(
        "qnx_rt_compare",
        "Compare baseline vs. candidate latency samples using Mann-Whitney U and bootstrap CI.",
        {
            "baseline_samples": {"type": "array", "description": "Baseline latency samples (us)."},
            "candidate_samples": {"type": "array", "description": "Candidate latency samples (us)."},
            "baseline_trace": {"type": "string", "description": "Baseline trace path/content."},
            "candidate_trace": {"type": "string", "description": "Candidate trace path/content."},
            "n_boot": {"type": "integer", "description": "Bootstrap iterations.", "default": 500},
            "ci": {"type": "number", "description": "Confidence interval.", "default": 0.95},
            "target": {"type": "string", "description": "Target identifier."},
            "timing_grade": {"type": "string", "description": "Timing grade override."},
        },
    ),
    _tool(
        "qnx_rt_report",
        "Generate a standalone SVG histogram + HTML summary report from a trace.",
        {
            "trace_source": {"type": "string", "description": "Path to trace file or raw trace string."},
            "events": {"type": "array", "description": "List of trace event objects."},
            "budgets_source": {"description": "Optional budgets path or dict."},
            "include_rta": {"type": "boolean", "description": "Include RTA in report.", "default": True},
            "include_analyses": {"type": "array", "description": "Analysis kinds to include."},
            "output_path": {"type": "string", "description": "Optional HTML output file path."},
            "title": {"type": "string", "description": "Report title.", "default": "QNX Real-Time Evidence Report"},
            "target": {"type": "string", "description": "Target identifier."},
            "timing_grade": {"type": "string", "description": "Timing grade override."},
        },
    ),
    # M2: Scaffolding (2)
    _tool(
        "qnx_scaffold_project",
        "Scaffold a QNX 8.0 C/C++ project from a deterministic template (rt_loop, ipc_server, resmgr, ort_worker).",
        {
            "name": {"type": "string", "description": "Project name."},
            "template": {"type": "string", "description": "Template key.", "default": "rt_loop"},
            "dry_run": {"type": "boolean", "description": "If true, preview planned files without writing.", "default": True},
            "output_dir": {"type": "string", "description": "Optional target directory when dry_run is false."},
        },
        required=["name"],
    ),
    _tool(
        "qnx_scaffold_resmgr",
        "Scaffold a QNX 8.0 iofunc/resmgr resource manager skeleton.",
        {
            "name": {"type": "string", "description": "Resource manager project name."},
            "device_path": {"type": "string", "description": "QNX device mount path.", "default": "/dev/qak0"},
            "dry_run": {"type": "boolean", "description": "If true, preview planned files without writing.", "default": True},
            "output_dir": {"type": "string", "description": "Optional target directory when dry_run is false."},
        },
        required=["name"],
    ),
    # M6: Introspection (3)
    _tool(
        "qnx_pidin_parse",
        "Parse QNX `pidin` output into structured process/thread records and blocking diagnostics.",
        {"pidin_output": {"type": "string", "description": "Raw output from QNX `pidin`."}},
        required=["pidin_output"],
    ),
    _tool(
        "qnx_slay_check",
        "Evaluate safety pre-checks before running `slay` on a QNX process or PID.",
        {
            "process_name_or_pid": {"type": "string", "description": "Target process name or numeric PID."},
            "pidin_output": {"type": "string", "description": "Optional `pidin` output for blocked-client analysis.", "default": ""},
            "signal": {"type": "string", "description": "Signal name or number.", "default": "SIGTERM"},
            "force": {"type": "boolean", "description": "Whether -f force flag is intended.", "default": False},
        },
        required=["process_name_or_pid"],
    ),
    _tool(
        "qnx_hogs_top",
        "Parse QNX `hogs` CPU utilization output and rank top consumers.",
        {
            "hogs_output": {"type": "string", "description": "Raw output from QNX `hogs`."},
            "top_n": {"type": "integer", "description": "Maximum number of top consumers to return.", "default": 10},
            "cpu_threshold_pct": {"type": "number", "description": "Alert threshold percentage.", "default": 50.0},
        },
        required=["hogs_output"],
    ),
    # M7: Porting Audit (2)
    _tool(
        "qnx_port_audit",
        "Audit C/C++/CMake source file, directory, or raw snippet for QNX 8.0 portability.",
        {
            "source_path_or_text": {"type": "string", "description": "Path to file/directory or raw source text."},
            "project_name": {"type": "string", "description": "Project label for the audit report.", "default": "port"},
        },
        required=["source_path_or_text"],
    ),
    _tool(
        "qnx_port_patch_check",
        "Verify a unified diff patch for QNX 8.0 porting hygiene and safety.",
        {
            "diff_text": {"type": "string", "description": "Unified diff text."},
            "allow_unsafe": {"type": "boolean", "description": "Allow errors without failing approval.", "default": False},
        },
        required=["diff_text"],
    ),
    # M8: Image & Security (2)
    _tool(
        "qnx_ifs_audit",
        "Audit a QNX mkifs .build file for image security and determinism hygiene.",
        {"build_file_text": {"type": "string", "description": "Raw mkifs .build file text."}},
        required=["build_file_text"],
    ),
    _tool(
        "qnx_secpol_check",
        "Audit a QNX secpol security policy configuration for least-privilege compliance.",
        {"policy_text": {"type": "string", "description": "Raw secpol policy text."}},
        required=["policy_text"],
    ),
    # M9: Deterministic Inference (2)
    _tool(
        "qnx_infer_benchmark",
        "Summarize inference latency samples (us) and evaluate real-time budget compliance.",
        {
            "samples_us": {"type": "array", "description": "List of inference latency samples in microseconds."},
            "budget_us": {"type": "number", "description": "P99 latency budget in microseconds.", "default": 5000.0},
        },
        required=["samples_us"],
    ),
    _tool(
        "qnx_ort_worker_check",
        "Verify ONNX Runtime (ORT) C-worker model path, schema contract, and RT readiness.",
        {"model_path": {"type": "string", "description": "Path to ONNX model file.", "default": "/tmp/risk_model.onnx"}},
    ),
    # M10: Simulation Bridge (2)
    _tool(
        "qnx_sim_bridge_status",
        "Return status and capabilities of the QNX deterministic simulation bridge.",
        {},
    ),
    _tool(
        "qnx_sim_step",
        "Advance the deterministic simulation plant by one step of `dt_ms` milliseconds.",
        {
            "action": {"description": "Scalar, list, or dict action applied to the plant."},
            "dt_ms": {"type": "number", "description": "Step duration in milliseconds.", "default": 10.0},
        },
        required=["action"],
    ),
    # M11: Assurance & CI Gate (2)
    _tool(
        "qnx_assurance_case",
        "Assemble and score a structured GSN-style assurance case for a QNX target.",
        {
            "system_name": {"type": "string", "description": "Target system name."},
            "evidence": {"type": "object", "description": "Observed evidence dictionary."},
            "claims": {"type": "array", "description": "Optional custom claim definitions."},
        },
        required=["system_name"],
    ),
    _tool(
        "qnx_ci_gate_eval",
        "Evaluate deterministic CI/Tollgate pass/fail criteria against metrics and policy.",
        {
            "metrics": {"type": "object", "description": "Observed CI metrics dictionary."},
            "policy": {"type": "object", "description": "Optional policy threshold overrides."},
        },
        required=["metrics"],
    ),
    # M12: Server Quality (2)
    _tool(
        "qnx_mcp_health",
        "Return MCP server health, Python runtime info, and module readiness.",
        {},
    ),
    _tool(
        "qnx_tool_audit",
        "Audit all registered MCP tools for handler parity and JSON schema validity.",
        {},
    ),
    # Core Job Management (2)
    _tool(
        "qnx_job_status",
        "Check status and log tail for a background qnx-kit job.",
        {
            "job_id": {"type": "string", "description": "Job ID returned by job_start / qnx_target_up."},
            "tail_lines": {"type": "integer", "description": "Log tail line count.", "default": 40},
        },
        required=["job_id"],
    ),
    _tool(
        "qnx_job_cancel",
        "Cancel a running background qnx-kit job.",
        {
            "job_id": {"type": "string", "description": "Job ID to terminate."},
        },
        required=["job_id"],
    ),
]


def _qnx_env_check(brief: bool = False) -> Dict[str, Any]:
    return run_doctor(brief=brief)


def _qnx_version() -> Dict[str, Any]:
    return {
        "status": "ok",
        "name": "qnx-agentic-kit",
        "version": "0.1.0",
        "target": "QNX 8.0 Harness Adapter",
    }


_TOOL_HANDLERS: Dict[str, Callable[..., Any]] = {
    # Core
    "qnx_env_check": _qnx_env_check,
    "qnx_version": _qnx_version,
    # M1
    "qnx_docs_search": qnx_docs_search,
    "qnx_api_lookup": qnx_api_lookup,
    "qnx_docs_fetch": qnx_docs_fetch,
    "qnx_explain_error": qnx_explain_error,
    "qnx_utility_usage": qnx_utility_usage,
    # M3
    "qnx_rt_lint": qnx_rt_lint,
    "qnx_rt_lint_explain": qnx_rt_lint_explain,
    # M4
    "qnx_target_up": qnx_target_up,
    "qnx_target_down": qnx_target_down,
    "qnx_target_status": qnx_target_status,
    "qnx_build": qnx_build,
    "qnx_deploy_run": qnx_deploy_run,
    "qnx_get_crash": qnx_get_crash,
    "qnx_logs": qnx_logs,
    # M5
    "qnx_rt_trace_ingest": qnx_rt_trace_ingest,
    "qnx_rt_analyze": qnx_rt_analyze,
    "qnx_rt_schedulability": qnx_rt_schedulability,
    "qnx_rt_budget_check": qnx_rt_budget_check,
    "qnx_rt_compare": qnx_rt_compare,
    "qnx_rt_report": qnx_rt_report,
    # M2
    "qnx_scaffold_project": qnx_scaffold_project,
    "qnx_scaffold_resmgr": qnx_scaffold_resmgr,
    # M6
    "qnx_pidin_parse": qnx_pidin_parse,
    "qnx_slay_check": qnx_slay_check,
    "qnx_hogs_top": qnx_hogs_top,
    # M7
    "qnx_port_audit": qnx_port_audit,
    "qnx_port_patch_check": qnx_port_patch_check,
    # M8
    "qnx_ifs_audit": qnx_ifs_audit,
    "qnx_secpol_check": qnx_secpol_check,
    # M9
    "qnx_infer_benchmark": qnx_infer_benchmark,
    "qnx_ort_worker_check": qnx_ort_worker_check,
    # M10
    "qnx_sim_bridge_status": qnx_sim_bridge_status,
    "qnx_sim_step": qnx_sim_step,
    # M11
    "qnx_assurance_case": qnx_assurance_case,
    "qnx_ci_gate_eval": qnx_ci_gate_eval,
    # M12
    "qnx_mcp_health": qnx_mcp_health,
    "qnx_tool_audit": qnx_tool_audit,
    # Jobs
    "qnx_job_status": job_status,
    "qnx_job_cancel": job_cancel,
}


def handle_initialize(req_id: Any, params: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {
                    "listChanged": False,
                },
            },
            "serverInfo": SERVER_INFO,
        },
    }


def handle_tools_list(req_id: Any) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "tools": AVAILABLE_TOOLS,
        },
    }


def handle_tool_call(req_id: Any, params: Dict[str, Any]) -> Dict[str, Any]:
    tool_name = params.get("name")
    args = params.get("arguments") or {}

    handler = _TOOL_HANDLERS.get(tool_name)
    if handler is None:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32601,
                "message": f"Tool '{tool_name}' not found",
            },
        }

    try:
        result = handler(**args)
        text_output = result if isinstance(result, str) else json.dumps(result, indent=2, default=str)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": text_output}],
                "isError": False,
            },
        }
    except TypeError as exc:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32602,
                "message": f"Invalid parameters for '{tool_name}': {exc}",
            },
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps({"status": "error", "error": str(exc)})}],
                "isError": True,
            },
        }


def process_message(line: str) -> None:
    if not line.strip():
        return
    try:
        msg = json.loads(line)
    except json.JSONDecodeError as exc:
        err_resp = {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32700, "message": f"Parse error: {exc}"},
        }
        sys.stdout.write(json.dumps(err_resp) + "\n")
        sys.stdout.flush()
        return

    if not isinstance(msg, dict):
        return

    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    response = None

    if method == "initialize":
        response = handle_initialize(req_id, params)
    elif method == "notifications/initialized":
        return
    elif method == "tools/list":
        response = handle_tools_list(req_id)
    elif method == "tools/call":
        response = handle_tool_call(req_id, params)
    elif req_id is not None:
        response = {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32601,
                "message": f"Method '{method}' not implemented",
            },
        }

    if response:
        out_str = json.dumps(response)
        sys.stdout.write(out_str + "\n")
        sys.stdout.flush()


def main() -> None:
    for line in sys.stdin:
        process_message(line)


if __name__ == "__main__":
    main()
