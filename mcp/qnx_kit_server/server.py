"""qnx-kit: Model Context Protocol (MCP) server for QNX 8.0 real-time development.

Provides 53 typed MCP tools across Core/Jobs and Modules M1–M12, with
ToolAnnotations, outputSchema + structuredContent, QAK_WORKSPACE path
confinement, cooperative `notifications/cancelled` handling, and structured
QakToolError envelopes.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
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
    from .runtime_guard import QakToolError, bind_call_context, cancel_request
    from .modules.m01_docs import (
        qnx_api_lookup,
        qnx_docs_fetch,
        qnx_docs_search,
        qnx_explain_error,
        qnx_utility_usage,
    )
    from .modules.m02_scaffold import (
        qnx_scaffold_project,
        qnx_scaffold_resmgr,
    )
    from .modules.m03_lint import (
        qnx_rt_lint,
        qnx_rt_lint_explain,
    )
    from .modules.m04_build_run import (
        qnx_build,
        qnx_deploy_run,
        qnx_file_get,
        qnx_file_list,
        qnx_file_put,
        qnx_get_crash,
        qnx_logs,
        qnx_process_stop,
        qnx_run_poll,
        qnx_run_start,
        qnx_run_stop,
        qnx_target_down,
        qnx_target_register,
        qnx_target_status,
        qnx_target_unregister,
        qnx_target_up,
    )
    from .modules.m05_evidence import (
        qnx_rt_analyze,
        qnx_rt_budget_check,
        qnx_rt_capture_kev,
        qnx_rt_compare,
        qnx_rt_report,
        qnx_rt_schedulability,
        qnx_rt_trace_ingest,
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
        qnx_decision_probe,
        qnx_infer_benchmark,
        qnx_ort_worker_check,
        qnx_tokenizer_parity,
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
    from mcp.qnx_kit_server.runtime_guard import QakToolError, bind_call_context, cancel_request
    from mcp.qnx_kit_server.modules.m01_docs import (
        qnx_api_lookup,
        qnx_docs_fetch,
        qnx_docs_search,
        qnx_explain_error,
        qnx_utility_usage,
    )
    from mcp.qnx_kit_server.modules.m02_scaffold import (
        qnx_scaffold_project,
        qnx_scaffold_resmgr,
    )
    from mcp.qnx_kit_server.modules.m03_lint import (
        qnx_rt_lint,
        qnx_rt_lint_explain,
    )
    from mcp.qnx_kit_server.modules.m04_build_run import (
        qnx_build,
        qnx_deploy_run,
        qnx_file_get,
        qnx_file_list,
        qnx_file_put,
        qnx_get_crash,
        qnx_logs,
        qnx_process_stop,
        qnx_run_poll,
        qnx_run_start,
        qnx_run_stop,
        qnx_target_down,
        qnx_target_register,
        qnx_target_status,
        qnx_target_unregister,
        qnx_target_up,
    )
    from mcp.qnx_kit_server.modules.m05_evidence import (
        qnx_rt_analyze,
        qnx_rt_budget_check,
        qnx_rt_capture_kev,
        qnx_rt_compare,
        qnx_rt_report,
        qnx_rt_schedulability,
        qnx_rt_trace_ingest,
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
        qnx_decision_probe,
        qnx_infer_benchmark,
        qnx_ort_worker_check,
        qnx_tokenizer_parity,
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
    "version": "0.2.0",
}

_WRITE_LOCK = threading.Lock()
_DEFAULT_OUTPUT_SCHEMA: Dict[str, Any] = {"type": "object", "additionalProperties": True}


def _schema(properties: Dict[str, Any], required: List[str] | None = None) -> Dict[str, Any]:
    s: Dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        s["required"] = required
    return s


def _tool(
    name: str,
    description: str,
    properties: Dict[str, Any],
    required: List[str] | None = None,
    *,
    read_only: bool = True,
    destructive: bool = False,
    idempotent: bool = True,
) -> Dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": _schema(properties, required),
        "outputSchema": _DEFAULT_OUTPUT_SCHEMA,
        "annotations": {
            "readOnlyHint": read_only,
            "destructiveHint": destructive,
            "idempotentHint": idempotent,
            "openWorldHint": False,
        },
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
    # M4: Build, Run, Target Registry, Crash & File/Process Ops (16)
    _tool(
        "qnx_target_up",
        "Start the QNX target (QEMU, Serial, or offline Replay driver).",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu', 'serial', or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "image_dir": {"type": "string", "description": "Optional directory with QNX IFS image."},
            "fixture_dir": {"type": "string", "description": "Optional fixture directory for replay driver."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
        read_only=False,
        destructive=False,
        idempotent=True,
    ),
    _tool(
        "qnx_target_down",
        "Stop the QNX target.",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu', 'serial', or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
        },
        read_only=False,
        destructive=True,
        idempotent=True,
    ),
    _tool(
        "qnx_target_status",
        "Query QNX target running status and registered SSH/QEMU targets.",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu', 'serial', or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
            "target": {"type": "string", "description": "Optional registered target name."},
        },
    ),
    _tool(
        "qnx_target_register",
        "Register an existing QNX 8.0 SSH-only target (hardware board or AWS Graviton AMI) with host-key pinning.",
        {
            "name": {"type": "string", "description": "Target identifier ([a-z][a-z0-9_-]{0,31})."},
            "host": {"type": "string", "description": "Hostname or IP allowed by QAK_SSH_HOSTS."},
            "arch": {"type": "string", "description": "Target architecture (x86_64 or aarch64le).", "default": "aarch64le"},
            "user": {"type": "string", "description": "SSH login user.", "default": "qnxuser"},
            "port": {"type": "integer", "description": "SSH port.", "default": 22},
            "key": {"type": "string", "description": "Optional SSH private key path."},
            "host_key_fingerprint": {"type": "string", "description": "Expected SHA256:... SSH host key fingerprint."},
        },
        required=["name", "host"],
        read_only=False,
        destructive=False,
        idempotent=False,
    ),
    _tool(
        "qnx_target_unregister",
        "Forget a registered SSH-only QNX target and its pinned host key locally.",
        {
            "name": {"type": "string", "description": "Registered target name."},
            "confirm": {"type": "string", "description": "Must repeat target name to confirm."},
        },
        required=["name", "confirm"],
        read_only=False,
        destructive=True,
        idempotent=True,
    ),
    _tool(
        "qnx_build",
        "Build or clean a QNX C/C++, Rust, or Python project with flag allowlist & structured compiler diagnostics.",
        {
            "project_dir": {"type": "string", "description": "Path to project root."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "mode": {"type": "string", "description": "Build mode (debug/release).", "default": "debug"},
            "clean": {"type": "boolean", "description": "Clean instead of building.", "default": False},
            "target": {"type": "string", "description": "Optional registered target to infer arch from."},
            "cflags": {"type": "array", "description": "Optional allowlisted compiler flags."},
            "ldflags": {"type": "array", "description": "Optional allowlisted linker flags."},
            "make_args": {"type": "array", "description": "Optional allowlisted make arguments."},
        },
        required=["project_dir"],
        read_only=False,
        destructive=True,
        idempotent=False,
    ),
    _tool(
        "qnx_deploy_run",
        "Deploy an artifact (content-addressed when runner active) or run remote_binary on QNX under timeout & process-group isolation.",
        {
            "local_path": {"type": "string", "description": "Local binary/file path."},
            "remote_path": {"type": "string", "description": "Destination path on target (legacy scp mode)."},
            "cmd": {"type": "string", "description": "Optional shell command (legacy mode)."},
            "timeout_s": {"type": "integer", "description": "Execution timeout in seconds.", "default": 30},
            "driver": {"type": "string", "description": "Target driver ('qemu', 'serial', or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "fixture_dir": {"type": "string", "description": "Optional replay fixture directory."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
            "target": {"type": "string", "description": "Optional registered target name."},
            "args": {"type": "array", "description": "Argv list passed directly via qnx_kit_run without a shell."},
            "remote_binary": {"type": "string", "description": "Existing binary on target under /tmp or /data (never a shell/sysbin)."},
            "run_as": {"type": "string", "description": "Optional non-root uid:gid privilege drop."},
        },
        read_only=False,
        destructive=True,
        idempotent=False,
    ),
    _tool(
        "qnx_run_start",
        "Start a bounded background service/process on QNX via `qnx_kit_run -B`.",
        {
            "target": {"type": "string", "description": "Target name.", "default": "qemu"},
            "binary": {"type": "string", "description": "Host binary path."},
            "remote_binary": {"type": "string", "description": "Existing target binary under /tmp or /data."},
            "args": {"type": "array", "description": "Argv list."},
            "timeout_s": {"type": "integer", "description": "Wall-clock lifetime limit in seconds.", "default": 300},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
        read_only=False,
        destructive=True,
        idempotent=False,
    ),
    _tool(
        "qnx_run_poll",
        "Poll a background QNX run with byte-cursor offsets for incremental stdout/stderr.",
        {
            "run_id": {"type": "string", "description": "Run ID from qnx_run_start."},
            "target": {"type": "string", "description": "Target name.", "default": "qemu"},
            "stdout_offset": {"type": "integer", "description": "Byte offset for stdout.", "default": 0},
            "stderr_offset": {"type": "integer", "description": "Byte offset for stderr.", "default": 0},
            "max_kb": {"type": "integer", "description": "Max KiB per stream (1..1024).", "default": 64},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
        required=["run_id"],
    ),
    _tool(
        "qnx_run_stop",
        "Stop a background QNX run through its owning runner's control FIFO.",
        {
            "run_id": {"type": "string", "description": "Run ID from qnx_run_start."},
            "target": {"type": "string", "description": "Target name.", "default": "qemu"},
            "wait_ms": {"type": "integer", "description": "Grace wait in ms.", "default": 3000},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
        required=["run_id"],
        read_only=False,
        destructive=True,
        idempotent=True,
    ),
    _tool(
        "qnx_get_crash",
        "Retrieve crash/core dump; verifies core provenance (exe, PID, GNU build ID) and extracts GDB/MI2 backtrace & locals.",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu', 'serial', or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "fixture_dir": {"type": "string", "description": "Optional replay fixture directory."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
            "target": {"type": "string", "description": "Optional registered target name."},
            "run_id": {"type": "string", "description": "Run ID from qnx_deploy_run."},
            "core_path": {"type": "string", "description": "Explicit remote core path (requires binary)."},
            "binary": {"type": "string", "description": "Host unstripped binary path."},
            "max_frames": {"type": "integer", "description": "Max backtrace frames.", "default": 32},
            "locals_frames": {"type": "integer", "description": "Frames to inspect locals.", "default": 3},
            "max_core_mb": {"type": "integer", "description": "Max core size in MiB.", "default": 512},
        },
    ),
    _tool(
        "qnx_logs",
        "Fetch and parse slog2 system logs from the QNX target (non-blocking, filterable).",
        {
            "driver": {"type": "string", "description": "Target driver ('qemu', 'serial', or 'replay')."},
            "arch": {"type": "string", "description": "Target architecture.", "default": "x86_64"},
            "fixture_dir": {"type": "string", "description": "Optional replay fixture directory."},
            "ssh_port": {"type": "integer", "description": "SSH port for QEMU target.", "default": 2222},
            "target": {"type": "string", "description": "Optional registered target name."},
            "process": {"type": "string", "description": "Filter by process name or PID."},
            "min_severity": {"type": "string", "description": "Filter minimum severity (shutdown..debug2)."},
            "contains": {"type": "string", "description": "Substring filter on message."},
            "since_s": {"type": "number", "description": "Only entries from last N seconds."},
            "limit": {"type": "integer", "description": "Max returned entries (1..5000).", "default": 200},
        },
    ),
    _tool(
        "qnx_process_stop",
        "Stop a non-system QNX process verified by /proc/<pid>/ctl start_time token and exefile.",
        {
            "pid": {"type": "integer", "description": "Target PID (>1)."},
            "target": {"type": "string", "description": "Target name.", "default": "qemu"},
            "signal": {"type": "string", "description": "Signal name (TERM, INT, HUP, QUIT, USR1, USR2, KILL).", "default": "TERM"},
            "grace_s": {"type": "number", "description": "Grace period in seconds.", "default": 1.0},
            "kill_after_grace": {"type": "boolean", "description": "Send SIGKILL if still alive after grace.", "default": False},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
        required=["pid"],
        read_only=False,
        destructive=True,
        idempotent=False,
    ),
    _tool(
        "qnx_file_put",
        "Upload a file into /tmp or /data on QNX with O_NOFOLLOW traversal checks and SHA-256 verification.",
        {
            "local_path": {"type": "string", "description": "Host file path inside QAK_WORKSPACE."},
            "remote_path": {"type": "string", "description": "Target path under /tmp or /data."},
            "target": {"type": "string", "description": "Target name.", "default": "qemu"},
            "overwrite": {"type": "boolean", "description": "Allow replacing existing regular file.", "default": False},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
        required=["local_path", "remote_path"],
        read_only=False,
        destructive=True,
        idempotent=False,
    ),
    _tool(
        "qnx_file_get",
        "Download a remote QNX file with SHA-256 verification into QAK_WORKSPACE.",
        {
            "remote_path": {"type": "string", "description": "Target file path."},
            "local_path": {"type": "string", "description": "Destination host path inside QAK_WORKSPACE."},
            "target": {"type": "string", "description": "Target name.", "default": "qemu"},
            "overwrite": {"type": "boolean", "description": "Allow replacing existing file.", "default": False},
            "max_mb": {"type": "integer", "description": "Max download size in MiB.", "default": 32},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
        required=["remote_path", "local_path"],
        read_only=False,
        destructive=False,
        idempotent=False,
    ),
    _tool(
        "qnx_file_list",
        "List a QNX target directory read-only via lstat without following symlinks.",
        {
            "path": {"type": "string", "description": "Remote directory path.", "default": "/tmp"},
            "target": {"type": "string", "description": "Target name.", "default": "qemu"},
            "max_entries": {"type": "integer", "description": "Maximum entries (1..1000).", "default": 200},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
    ),
    # M5: Real-Time Evidence (7)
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
        "qnx_rt_capture_kev",
        "Capture a live QNX .kev kernel trace via tracelogger+traceprinter (or ingest traceprinter text) and summarize.",
        {
            "kev_path": {"type": "string", "description": "Remote .kev trace file path.", "default": "/tmp/trace.kev"},
            "duration_s": {"type": "integer", "description": "Capture duration in seconds (1..30).", "default": 2},
            "traceprinter_text": {"type": "string", "description": "Optional pre-captured traceprinter text."},
            "ssh_host": {"type": "string", "description": "Optional SSH host (e.g. qnxuser@127.0.0.1)."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
            "ssh_key": {"type": "string", "description": "Optional SSH private key path."},
            "target": {"type": "string", "description": "Target identifier for timing grade."},
            "timing_grade": {"type": "string", "description": "Timing grade override (A, B, C)."},
        },
        read_only=False,
        destructive=False,
        idempotent=False,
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
        read_only=False,
        destructive=False,
        idempotent=True,
    ),
    # M2: Scaffolding (2)
    _tool(
        "qnx_scaffold_project",
        "Scaffold a QNX 8.0 C/C++ project from a deterministic template (rt_loop, ipc_server, resmgr, ort_worker, decision_adapter).",
        {
            "name": {"type": "string", "description": "Project name."},
            "template": {"type": "string", "description": "Template key.", "default": "rt_loop"},
            "dry_run": {"type": "boolean", "description": "If true, preview planned files without writing.", "default": True},
            "output_dir": {"type": "string", "description": "Optional target directory when dry_run is false."},
            "overwrite": {"type": "boolean", "description": "Allow overwriting existing files.", "default": False},
        },
        required=["name"],
        read_only=False,
        destructive=False,
        idempotent=False,
    ),
    _tool(
        "qnx_scaffold_resmgr",
        "Scaffold a QNX 8.0 iofunc/resmgr resource manager skeleton.",
        {
            "name": {"type": "string", "description": "Resource manager project name."},
            "device_path": {"type": "string", "description": "QNX device mount path.", "default": "/dev/qak0"},
            "dry_run": {"type": "boolean", "description": "If true, preview planned files without writing.", "default": True},
            "output_dir": {"type": "string", "description": "Optional target directory when dry_run is false."},
            "overwrite": {"type": "boolean", "description": "Allow overwriting existing files.", "default": False},
        },
        required=["name"],
        read_only=False,
        destructive=False,
        idempotent=False,
    ),
    # M6: Introspection (3)
    _tool(
        "qnx_pidin_parse",
        "Parse QNX `pidin` output or query a live target directly into structured process/thread records and blocking diagnostics.",
        {
            "pidin_output": {"type": "string", "description": "Raw output from QNX `pidin`.", "default": ""},
            "target": {"type": "string", "description": "Optional live target name to query directly."},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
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
        "Parse QNX `hogs` CPU utilization output or query a live target directly and rank top consumers.",
        {
            "hogs_output": {"type": "string", "description": "Raw output from QNX `hogs`.", "default": ""},
            "top_n": {"type": "integer", "description": "Maximum number of top consumers to return.", "default": 10},
            "cpu_threshold_pct": {"type": "number", "description": "Alert threshold percentage.", "default": 50.0},
            "target": {"type": "string", "description": "Optional live target name to query directly."},
            "driver": {"type": "string", "description": "Optional driver override ('replay')."},
            "ssh_port": {"type": "integer", "description": "SSH port.", "default": 2222},
        },
    ),
    # M7: Porting Audit (2)
    _tool(
        "qnx_port_audit",
        "Audit C/C++/CMake source file, directory, or raw snippet against 36+ QNX 8.0 portability rules.",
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
    # M9: Deterministic Inference (4)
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
    _tool(
        "qnx_decision_probe",
        "Probe /v1/systemone or /v1/decisions endpoint and lint decision_manifest.yaml SPDX policy.",
        {
            "endpoint_url": {"type": "string", "description": "HTTP decision endpoint URL.", "default": "http://127.0.0.1:8081/v1/systemone"},
            "manifest_path": {"type": "string", "description": "Optional decision_manifest.yaml path.", "default": ""},
            "timeout_sec": {"type": "number", "description": "Request timeout in seconds.", "default": 3.0},
        },
    ),
    _tool(
        "qnx_tokenizer_parity",
        "Inspect HuggingFace tokenizer.json (BPE/Unigram/WordPiece) and verify parity metadata.",
        {
            "tokenizer_json": {"type": "string", "description": "Path to tokenizer.json file."},
            "sample_text": {"type": "string", "description": "Sample prompt string.", "default": "Is read-only telemetry safe?"},
        },
        required=["tokenizer_json"],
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
        read_only=False,
        destructive=False,
        idempotent=False,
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
        read_only=False,
        destructive=True,
        idempotent=True,
    ),
]

_TOOL_SCHEMAS: Dict[str, Dict[str, Any]] = {t["name"]: t["inputSchema"] for t in AVAILABLE_TOOLS}


def _qnx_env_check(brief: bool = False) -> Dict[str, Any]:
    return run_doctor(brief=brief)


def _qnx_version() -> Dict[str, Any]:
    return {
        "status": "ok",
        "name": "qnx-agentic-kit",
        "version": SERVER_INFO["version"],
        "target": "QNX 8.0 Harness Adapter",
        "registered_tools": len(AVAILABLE_TOOLS),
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
    "qnx_target_register": qnx_target_register,
    "qnx_target_unregister": qnx_target_unregister,
    "qnx_build": qnx_build,
    "qnx_deploy_run": qnx_deploy_run,
    "qnx_run_start": qnx_run_start,
    "qnx_run_poll": qnx_run_poll,
    "qnx_run_stop": qnx_run_stop,
    "qnx_get_crash": qnx_get_crash,
    "qnx_logs": qnx_logs,
    "qnx_process_stop": qnx_process_stop,
    "qnx_file_put": qnx_file_put,
    "qnx_file_get": qnx_file_get,
    "qnx_file_list": qnx_file_list,
    # M5
    "qnx_rt_trace_ingest": qnx_rt_trace_ingest,
    "qnx_rt_capture_kev": qnx_rt_capture_kev,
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
    "qnx_decision_probe": qnx_decision_probe,
    "qnx_tokenizer_parity": qnx_tokenizer_parity,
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


def _validate_args(tool_name: str, args: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(args, dict):
        return {
            "ok": False,
            "status": "error",
            "error": {"code": "invalid_argument", "message": "Tool arguments must be a JSON object."},
        }
    schema = _TOOL_SCHEMAS.get(tool_name)
    if not schema:
        return None
    missing = [k for k in schema.get("required", []) if k not in args or args[k] is None]
    if missing:
        return {
            "ok": False,
            "status": "error",
            "error": {
                "code": "invalid_argument",
                "message": f"Missing required parameter(s) for '{tool_name}': {', '.join(missing)}",
                "hint": "Supply all required fields declared in inputSchema.",
                "details": {"missing": missing},
            },
        }
    return None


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

    arg_err = _validate_args(str(tool_name), args)
    if arg_err is not None:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(arg_err, indent=2)}],
                "structuredContent": arg_err,
                "isError": True,
            },
        }

    try:
        with bind_call_context(req_id):
            result = handler(**args)
        is_err = isinstance(result, dict) and (result.get("ok") is False)
        text_output = result if isinstance(result, str) else json.dumps(result, indent=2, default=str)
        payload: Dict[str, Any] = {
            "content": [{"type": "text", "text": text_output}],
            "isError": is_err,
        }
        if isinstance(result, dict):
            payload["structuredContent"] = result
        return {"jsonrpc": "2.0", "id": req_id, "result": payload}
    except QakToolError as exc:
        err_dict = exc.to_dict()
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(err_dict, indent=2)}],
                "structuredContent": err_dict,
                "isError": True,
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
        err_dict = {"ok": False, "status": "error", "error": {"code": "internal_error", "message": str(exc)}}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(err_dict)}],
                "structuredContent": err_dict,
                "isError": True,
            },
        }


def _emit_response(response: Dict[str, Any]) -> None:
    out_str = json.dumps(response)
    with _WRITE_LOCK:
        sys.stdout.write(out_str + "\n")
        sys.stdout.flush()


def dispatch_message(msg: Dict[str, Any]) -> Dict[str, Any] | None:
    """Route a parsed JSON-RPC message and return an optional response dict."""
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "initialize":
        return handle_initialize(req_id, params)
    if method == "notifications/initialized":
        return None
    if method == "notifications/cancelled":
        if isinstance(params, dict) and "requestId" in params:
            cancel_request(params["requestId"])
        return None
    if method == "tools/list":
        return handle_tools_list(req_id)
    if method == "tools/call":
        return handle_tool_call(req_id, params)
    if req_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32601,
                "message": f"Method '{method}' not implemented",
            },
        }
    return None


def process_message(line: str) -> None:
    if not line.strip():
        return
    try:
        msg = json.loads(line)
    except json.JSONDecodeError as exc:
        _emit_response(
            {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
        )
        return

    if not isinstance(msg, dict):
        return

    response = dispatch_message(msg)
    if response:
        _emit_response(response)


def main() -> None:
    """Run concurrent stdio loop so `notifications/cancelled` can preempt active tool calls."""
    with ThreadPoolExecutor(max_workers=8, thread_name_prefix="qak-mcp") as pool:
        for line in sys.stdin:
            if not line.strip():
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                _emit_response(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": f"Parse error: {exc}"},
                    }
                )
                continue
            if not isinstance(msg, dict):
                continue
            method = msg.get("method")
            if method == "tools/call":
                def _run_call(m: Dict[str, Any] = msg) -> None:
                    resp = dispatch_message(m)
                    if resp:
                        _emit_response(resp)
                pool.submit(_run_call)
            else:
                resp = dispatch_message(msg)
                if resp:
                    _emit_response(resp)


if __name__ == "__main__":
    main()
