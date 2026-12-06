"""
Safe target operations for QNX 8.0:
  - Content-addressed deployment & qnx_kit_run invocation
  - Background run lifecycle: qnx_run_start, qnx_run_poll, qnx_run_stop
  - Symlink-safe file transfer/listing: qnx_file_put, qnx_file_get, qnx_file_list
  - /proc/<pid>/ctl verified stop: qnx_process_stop
  - Structured slog2info log parsing & live pidin/hogs querying

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ...runtime_guard import (
    QakToolError,
    check_host_path,
    check_remote_path,
    inspect_elf,
    run_bounded,
    sha256_file,
)
from .sdk_env import build_target_runner, normalize_arch, state_root
from .target_registry import (
    _ssh_base_options,
    known_hosts_path,
    load_registered_target,
    quote_argv,
    target_lock,
    target_state_dir,
)

REMOTE_BASE = "/tmp/qnx_kit"
SYSTEM_FORBIDDEN_DIRS = ("/proc/boot", "/bin", "/sbin", "/usr", "/system")
FORBIDDEN_SHELL_NAMES = (
    "sh", "ksh", "mksh", "pdksh", "bash", "dash", "ash", "zsh",
    "csh", "tcsh", "fish", "esh", "fesh", "uesh", "toybox", "busybox", "toysh",
)
SLOG2_SEVERITIES = ("shutdown", "critical", "error", "warning", "notice", "info", "debug1", "debug2")


def _remote_binary_roots() -> List[str]:
    raw = os.environ.get("QAK_REMOTE_BINARY_ROOTS") or os.environ.get("QNX_MCP_REMOTE_BINARY_ROOTS")
    if raw is None:
        return ["/tmp", "/data"]
    return [p.strip() for p in raw.split(":") if p.strip()]


def _path_under(path: str, prefix: str) -> bool:
    p = prefix.rstrip("/") or "/"
    return path == p or path.startswith(p if p == "/" else p + "/")


def validate_remote_binary_path(remote_binary: str) -> str:
    path = check_remote_path(remote_binary, field="remote_binary")
    if _path_under(path, REMOTE_BASE):
        raise QakToolError("path_not_allowed", f"{path} lies inside managed runner directory {REMOTE_BASE}.")
    for sys_d in SYSTEM_FORBIDDEN_DIRS:
        if _path_under(path, sys_d):
            raise QakToolError("path_not_allowed", f"{path} lies inside system directory {sys_d}.")
    base = path.rsplit("/", 1)[-1]
    if base in FORBIDDEN_SHELL_NAMES:
        raise QakToolError("path_not_allowed", f"{path} is a shell ({base}) and cannot be started directly.")
    roots = _remote_binary_roots()
    if not roots or not any(_path_under(path, r) for r in roots):
        raise QakToolError("path_not_allowed", f"{path} is outside QAK_REMOTE_BINARY_ROOTS ({roots}).")
    return path


def resolve_ssh_endpoint(
    target: Optional[str] = None,
    *,
    ssh_host: str = "127.0.0.1",
    ssh_port: int = 2222,
    ssh_user: str = "qnxuser",
    ssh_key: Optional[str] = None,
    arch: str = "x86_64",
) -> Dict[str, Any]:
    """Resolve target metadata for SSH-only registered targets or local QEMU SSH."""
    if target and target not in ("qemu", "default"):
        reg = load_registered_target(target)
        if reg:
            return {
                "name": target,
                "kind": "ssh",
                "host": reg["host"],
                "port": int(reg.get("port", 22)),
                "user": reg.get("user", "qnxuser"),
                "key": reg.get("key") or ssh_key,
                "arch": reg.get("arch", "aarch64le"),
                "strict_kh": known_hosts_path(target).is_file(),
            }
    return {
        "name": target or "qemu",
        "kind": "qemu",
        "host": ssh_host,
        "port": int(ssh_port),
        "user": ssh_user,
        "key": ssh_key,
        "arch": normalize_arch(arch),
        "strict_kh": False,
    }


def ssh_exec(ep: Dict[str, Any], remote_cmd: str, *, timeout_s: float = 30.0) -> Tuple[int, str, str]:
    ssh_bin = shutil.which("ssh")
    if not ssh_bin:
        raise QakToolError("tool_missing", "OpenSSH client (`ssh`) not found in PATH.")
    opts = _ssh_base_options(ep["name"], strict=ep["strict_kh"], key=ep.get("key"), port=ep["port"])
    if not ep["strict_kh"]:
        # Override to accept-new and dedicated qak known_hosts for local ephemeral QEMU
        kh = state_root() / "qnx_known_hosts"
        opts = [
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=5",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", f"UserKnownHostsFile={kh}",
        ]
        if ep.get("key"):
            opts.extend(["-i", ep["key"]])
    argv = [ssh_bin, "-p", str(ep["port"]), *opts, f"{ep['user']}@{ep['host']}", remote_cmd]
    res = run_bounded(argv, timeout_s=timeout_s)
    if res.cancelled:
        raise QakToolError("cancelled", "Remote SSH command cancelled.")
    if res.timed_out:
        raise QakToolError("timeout", f"SSH command timed out after {timeout_s}s.")
    return (
        res.returncode if res.returncode is not None else -1,
        res.stdout.decode("utf-8", "replace"),
        res.stderr.decode("utf-8", "replace"),
    )


def scp_transfer(ep: Dict[str, Any], src: str, dst: str, *, timeout_s: float = 120.0) -> None:
    scp_bin = shutil.which("scp")
    if not scp_bin:
        raise QakToolError("tool_missing", "OpenSSH `scp` not found in PATH.")
    kh = known_hosts_path(ep["name"]) if ep["strict_kh"] else (state_root() / "qnx_known_hosts")
    opts = [
        "-P", str(ep["port"]),
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=5",
        "-o", f"StrictHostKeyChecking={'yes' if ep['strict_kh'] else 'accept-new'}",
        "-o", f"UserKnownHostsFile={kh}",
    ]
    if ep.get("key"):
        opts.extend(["-i", ep["key"]])
    res = run_bounded([scp_bin, *opts, src, dst], timeout_s=timeout_s)
    if res.returncode != 0:
        raise QakToolError(
            "copy_failed",
            f"SCP transfer failed ({src} -> {dst}).",
            details={"stderr": res.stderr.decode("utf-8", "replace")[-400:]},
        )


def ensure_remote_runner(ep: Dict[str, Any]) -> str:
    """Ensure matching `qnx_kit_run` helper binary is uploaded to /tmp/qnx_kit/bin/."""
    local_runner, digest = build_target_runner(ep["arch"])
    remote_runner = f"{REMOTE_BASE}/bin/qnx_kit_run-{digest}"
    check_cmd = f"mkdir -p {REMOTE_BASE}/bin {REMOTE_BASE}/apps {REMOTE_BASE}/runs && test -x {shlex.quote(remote_runner)}"
    rc, _, _ = ssh_exec(ep, check_cmd, timeout_s=15.0)
    if rc != 0:
        part = f"{remote_runner}.part-{uuid.uuid4().hex[:8]}"
        scp_transfer(ep, str(local_runner), f"{ep['user']}@{ep['host']}:{part}", timeout_s=60.0)
        rc2, _, err2 = ssh_exec(
            ep,
            f"chmod 0755 {shlex.quote(part)} && mv -f {shlex.quote(part)} {shlex.quote(remote_runner)}",
            timeout_s=15.0,
        )
        if rc2 != 0:
            raise QakToolError("runner_failed", "Failed to install qnx_kit_run on target.", details={"stderr": err2})
    return remote_runner


def deploy_content_addressed(ep: Dict[str, Any], local_bin: Path, run_id: str) -> Dict[str, Any]:
    """Snapshot binary locally and upload content-addressed binary to target without ETXTBSY."""
    info = inspect_elf(local_bin)
    if not info or info.get("type") not in ("executable", "shared"):
        raise QakToolError("not_a_qnx_binary", f"{local_bin} is not a valid ELF executable.")
    digest = sha256_file(local_bin)
    snap_dir = target_state_dir(ep["name"]) / "runs" / run_id / "bin"
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_path = snap_dir / local_bin.name
    shutil.copy2(local_bin, snap_path)

    remote_dir = f"{REMOTE_BASE}/apps/{digest[:16]}"
    remote_path = f"{remote_dir}/{local_bin.name}"
    rc, _, _ = ssh_exec(ep, f"mkdir -p {shlex.quote(remote_dir)} && test -x {shlex.quote(remote_path)}", timeout_s=15.0)
    if rc != 0:
        part = f"{remote_path}.part-{uuid.uuid4().hex[:8]}"
        scp_transfer(ep, str(snap_path), f"{ep['user']}@{ep['host']}:{part}", timeout_s=120.0)
        rc2, _, err2 = ssh_exec(
            ep,
            f"chmod 0755 {shlex.quote(part)} && mv -f {shlex.quote(part)} {shlex.quote(remote_path)}",
            timeout_s=15.0,
        )
        if rc2 != 0:
            raise QakToolError("deploy_failed", "Failed to finalize remote binary upload.", details={"stderr": err2})
    return {
        "snapshot": str(snap_path),
        "sha256": digest,
        "build_id": info.get("build_id"),
        "remote_path": remote_path,
    }


def _parse_json_line(stdout: str, context_label: str) -> Dict[str, Any]:
    for ln in reversed(stdout.splitlines()):
        s = ln.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                pass
    raise QakToolError("runner_failed", f"Invalid JSON output from qnx_kit_run ({context_label}).", details={"stdout": stdout[-500:]})


# ---------------------------------------------------------------------------
# Background Run Tools (qnx_run_start / qnx_run_poll / qnx_run_stop)
# ---------------------------------------------------------------------------

def qnx_run_start(
    target: str = "qemu",
    binary: Optional[str] = None,
    remote_binary: Optional[str] = None,
    args: Optional[List[str]] = None,
    timeout_s: int = 300,
    driver: Optional[str] = None,
    arch: str = "x86_64",
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Start a bounded background process on the QNX target using `qnx_kit_run -B`."""
    if bool(binary) == bool(remote_binary):
        raise QakToolError("invalid_argument", "Provide exactly one of `binary` or `remote_binary`.")
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    run_id = f"r-{uuid.uuid4().hex[:12]}"
    if selected == "replay":
        return {
            "ok": True,
            "status": "running",
            "driver": "replay",
            "run_id": run_id,
            "target": target,
            "pid": 42420,
            "state": "running",
            "args": args or [],
            "replayed": True,
        }

    ep = resolve_ssh_endpoint(target, ssh_port=ssh_port, arch=arch)
    with target_lock(ep["name"], exclusive=False):
        runner = ensure_remote_runner(ep)
        if binary:
            local_bin = check_host_path(binary, field="binary", must_exist=True)
            dep = deploy_content_addressed(ep, local_bin, run_id)
            prog = dep["remote_path"]
        else:
            prog = validate_remote_binary_path(str(remote_binary))
            dep = {"snapshot": None, "sha256": None, "build_id": None, "remote_path": prog}

        bg_dir = f"{REMOTE_BASE}/runs/{run_id}"
        cmd_argv = [runner, "-B", bg_dir, "-t", str(int(timeout_s) * 1000), "--", prog, *(args or [])]
        _, out, err = ssh_exec(ep, quote_argv(cmd_argv), timeout_s=25.0)
        parsed = _parse_json_line(out, "run_start")
        if not parsed.get("ok"):
            raise QakToolError("runner_failed", parsed.get("error", "Background launch failed."), details={"stderr": err})

        rec = {
            "run_id": run_id,
            "target": ep["name"],
            "remote_dir": bg_dir,
            "remote_path": prog,
            "binary_snapshot": dep["snapshot"],
            "binary_sha256": dep["sha256"],
            "pid": parsed.get("pid"),
            "state": "running",
        }
        rec_file = target_state_dir(ep["name"]) / "runs" / run_id / "record.json"
        rec_file.parent.mkdir(parents=True, exist_ok=True)
        rec_file.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        return {"ok": True, "status": "running", **rec}


def qnx_run_poll(
    run_id: str,
    target: str = "qemu",
    stdout_offset: int = 0,
    stderr_offset: int = 0,
    max_kb: int = 64,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Poll a background QNX run with byte-cursor offsets for incremental stdout/stderr."""
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        return {
            "ok": True,
            "status": "finished",
            "driver": "replay",
            "run_id": run_id,
            "alive": False,
            "stdout": "[replay] background tick\n",
            "stdout_next": stdout_offset + 23,
            "stderr": "",
            "stderr_next": stderr_offset,
            "replayed": True,
        }
    ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
    bg_dir = f"{REMOTE_BASE}/runs/{run_id}"
    with target_lock(ep["name"], exclusive=False):
        runner = ensure_remote_runner(ep)
        max_b = max(1, min(1024, int(max_kb))) * 1024
        argv = [runner, "-P", bg_dir, "-O", str(int(stdout_offset)), "-E", str(int(stderr_offset)), "-L", str(max_b)]
        _, out, _ = ssh_exec(ep, quote_argv(argv), timeout_s=15.0)
        parsed = _parse_json_line(out, "run_poll")
        parsed["run_id"] = run_id
        parsed["target"] = ep["name"]
        parsed["status"] = "running" if parsed.get("alive") else "finished"
        return parsed


def qnx_run_stop(
    run_id: str,
    target: str = "qemu",
    wait_ms: int = 3000,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Stop a background QNX run through its owning runner's control FIFO."""
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        return {"ok": True, "status": "stopped", "driver": "replay", "run_id": run_id, "was_running": True, "acknowledged": True}
    ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
    bg_dir = f"{REMOTE_BASE}/runs/{run_id}"
    with target_lock(ep["name"], exclusive=False):
        runner = ensure_remote_runner(ep)
        argv = [runner, "-K", bg_dir, "-w", str(int(wait_ms))]
        _, out, _ = ssh_exec(ep, quote_argv(argv), timeout_s=15.0)
        parsed = _parse_json_line(out, "run_stop")
        parsed["run_id"] = run_id
        parsed["target"] = ep["name"]
        parsed["status"] = "stopped" if not parsed.get("still_running") else "running"
        return parsed


# ---------------------------------------------------------------------------
# Symlink-Safe File Ops (qnx_file_put / qnx_file_get / qnx_file_list)
# ---------------------------------------------------------------------------

def qnx_file_put(
    local_path: str,
    remote_path: str,
    target: str = "qemu",
    overwrite: bool = False,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Upload a host file into /tmp or /data on QNX with O_NOFOLLOW traversal checks and SHA-256 verification."""
    local_f = check_host_path(local_path, field="local_path", must_exist=True)
    rpath = check_remote_path(remote_path, field="remote_path")
    if not (_path_under(rpath, "/tmp") or _path_under(rpath, "/data")) or _path_under(rpath, REMOTE_BASE):
        raise QakToolError("path_not_allowed", f"remote_path {rpath} must lie under /tmp or /data (outside {REMOTE_BASE}).")

    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    digest = sha256_file(local_f)
    size = local_f.stat().st_size
    if selected == "replay":
        return {"ok": True, "status": "ok", "driver": "replay", "local_path": str(local_f), "remote_path": rpath, "sha256": digest, "size": size}

    root = "/tmp" if _path_under(rpath, "/tmp") else "/data"
    rel = rpath[len(root) :].lstrip("/")
    ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
    with target_lock(ep["name"], exclusive=False):
        runner = ensure_remote_runner(ep)
        tmp_remote = f"{REMOTE_BASE}/put-{uuid.uuid4().hex[:10]}"
        scp_transfer(ep, str(local_f), f"{ep['user']}@{ep['host']}:{tmp_remote}", timeout_s=120.0)
        argv = [runner, "-D", rel, "-r", root, "-x", REMOTE_BASE, "-c", "-I", tmp_remote]
        if not overwrite:
            argv.append("-n")
        _, out, _ = ssh_exec(ep, quote_argv(argv), timeout_s=20.0)
        parsed = _parse_json_line(out, "file_put")
        if not parsed.get("ok"):
            ssh_exec(ep, f"rm -f {shlex.quote(tmp_remote)}", timeout_s=10.0)
            code = "file_exists" if parsed.get("error") == "file_exists" else "path_not_allowed"
            raise QakToolError(code, parsed.get("detail") or parsed.get("error", "file_put refused"))
    return {"ok": True, "status": "ok", "target": ep["name"], "local_path": str(local_f), "remote_path": rpath, "sha256": digest, "size": size}


def qnx_file_get(
    remote_path: str,
    local_path: str,
    target: str = "qemu",
    overwrite: bool = False,
    max_mb: int = 32,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Download a remote QNX file with SHA-256 verification into QAK_WORKSPACE."""
    rpath = check_remote_path(remote_path, field="remote_path")
    dest = check_host_path(local_path, field="local_path")
    if dest.exists() and not overwrite:
        raise QakToolError("file_exists", f"Destination {dest} exists (set overwrite=True to replace).")

    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        return {"ok": True, "status": "ok", "driver": "replay", "remote_path": rpath, "local_path": str(dest), "size": 0, "replayed": True}

    ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
    with target_lock(ep["name"], exclusive=False):
        runner = ensure_remote_runner(ep)
        _, hout, _ = ssh_exec(ep, quote_argv([runner, "-H", rpath]), timeout_s=15.0)
        hinfo = _parse_json_line(hout, "file_get_hash")
        if not hinfo.get("ok"):
            raise QakToolError("file_not_found", hinfo.get("error", f"Remote file unavailable: {rpath}"))
        limit = int(max_mb) << 20
        if int(hinfo["size"]) > limit:
            raise QakToolError("file_too_large", f"Remote file exceeds max_mb={max_mb}.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(f".{dest.name}.{uuid.uuid4().hex[:8]}.part")
        try:
            scp_transfer(ep, f"{ep['user']}@{ep['host']}:{rpath}", str(part), timeout_s=120.0)
            actual_sha = sha256_file(part)
            if actual_sha != hinfo["sha256"]:
                raise QakToolError("copy_failed", "Downloaded file SHA-256 mismatch.")
            os.replace(part, dest)
        finally:
            with contextlib.suppress(OSError):
                part.unlink()
    return {"ok": True, "status": "ok", "target": ep["name"], "remote_path": rpath, "local_path": str(dest), "size": hinfo["size"], "sha256": hinfo["sha256"]}


def qnx_file_list(
    path: str = "/tmp",
    target: str = "qemu",
    max_entries: int = 200,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """List a QNX target directory read-only via lstat without following symlinks."""
    rpath = check_remote_path(path, field="path")
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        return {"ok": True, "status": "ok", "driver": "replay", "path": rpath, "entries": [], "total_entries": 0, "returned": 0, "truncated": False}
    ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
    with target_lock(ep["name"], exclusive=False):
        runner = ensure_remote_runner(ep)
        _, out, _ = ssh_exec(ep, quote_argv([runner, "-l", rpath, "-L", str(max(1, min(1000, int(max_entries))))]), timeout_s=35.0)
        parsed = _parse_json_line(out, "file_list")
        parsed["status"] = "ok" if parsed.get("ok") else "error"
        return parsed


# ---------------------------------------------------------------------------
# /proc-Verified Safe Process Stop (qnx_process_stop)
# ---------------------------------------------------------------------------

def qnx_process_stop(
    pid: int,
    target: str = "qemu",
    signal: str = "TERM",
    grace_s: float = 1.0,
    kill_after_grace: bool = False,
    driver: Optional[str] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Stop a non-system QNX process verified by /proc/<pid>/ctl start_time token and exefile."""
    if int(pid) <= 1:
        raise QakToolError("process_not_allowed", "PID 1 (procnto) cannot be stopped.")
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        return {"ok": True, "status": "ok", "driver": "replay", "pid": int(pid), "signal": signal, "exited": True, "still_running": False}

    ep = resolve_ssh_endpoint(target, ssh_port=ssh_port)
    with target_lock(ep["name"], exclusive=False):
        runner = ensure_remote_runner(ep)
        _, y_out, _ = ssh_exec(ep, quote_argv([runner, "-Y", str(int(pid))]), timeout_s=15.0)
        ident = _parse_json_line(y_out, "proc_inspect")
        if not ident.get("ok"):
            raise QakToolError("process_not_found", f"Process {pid} not found on {ep['name']}.")
        if ident.get("crit_proc"):
            raise QakToolError("process_not_allowed", f"Process {pid} is marked critical.")

        cmd_argv = [
            runner, "-Z", str(int(pid)),
            "-T", str(ident["start_ns"]),
            "-q", str(ident.get("map_path") or ""),
            "-s", signal,
            "-w", str(max(100, int(float(grace_s) * 1000))),
            "-x", f"{REMOTE_BASE}/bin",
        ]
        for root in _remote_binary_roots():
            cmd_argv.extend(["-A", root])
        for forbid in SYSTEM_FORBIDDEN_DIRS:
            cmd_argv.extend(["-F", forbid])
        if kill_after_grace:
            cmd_argv.append("-f")

        _, z_out, _ = ssh_exec(ep, quote_argv(cmd_argv), timeout_s=20.0)
        res = _parse_json_line(z_out, "proc_stop")
        if not res.get("ok"):
            raise QakToolError(res.get("error", "process_not_allowed"), res.get("detail", "Process stop refused."))
        res["status"] = "ok"
        res["target"] = ep["name"]
        return res


# ---------------------------------------------------------------------------
# Structured slog2 Parser (non-blocking slog2info -f -s -t)
# ---------------------------------------------------------------------------

_SLOG2_LINE_RE = re.compile(
    r"^(?P<ts>\d+(?:\.\d+)?)\s+(?P<buf>\S+)\s+(?P<pid>\d+)\s+(?P<sev>\d+)\s+(?P<msg>.*)$"
)


def parse_slog2_output(
    raw_stdout: str,
    *,
    process: Optional[str] = None,
    min_severity: Optional[str] = None,
    contains: Optional[str] = None,
    since_s: Optional[float] = None,
    limit: int = 200,
) -> Dict[str, Any]:
    """Parse structured entries from `date +%s && slog2info -f -s -t`."""
    lines = raw_stdout.splitlines()
    now_ts: Optional[float] = None
    body_lines = lines
    if lines and lines[0].strip().isdigit():
        now_ts = float(lines[0].strip())
        body_lines = lines[1:]

    entries: List[Dict[str, Any]] = []
    for ln in body_lines:
        m = _SLOG2_LINE_RE.match(ln.strip())
        if not m:
            continue
        sev_idx = int(m.group("sev"))
        sev_name = SLOG2_SEVERITIES[sev_idx] if 0 <= sev_idx < len(SLOG2_SEVERITIES) else str(sev_idx)
        entries.append(
            {
                "time": float(m.group("ts")),
                "buffer": m.group("buf"),
                "pid": int(m.group("pid")),
                "severity": sev_idx,
                "severity_name": sev_name,
                "message": m.group("msg"),
            }
        )

    total = len(entries)
    if process:
        if process.isdigit():
            entries = [e for e in entries if e["pid"] == int(process)]
        else:
            needle = process.lower()
            entries = [e for e in entries if needle in e["buffer"].lower() or needle in e["message"].lower()]
    if since_s is not None and now_ts is not None:
        entries = [e for e in entries if e["time"] >= (now_ts - float(since_s))]
    if min_severity and min_severity in SLOG2_SEVERITIES:
        cutoff = SLOG2_SEVERITIES.index(min_severity)
        entries = [e for e in entries if e["severity"] <= cutoff]
    if contains:
        c = contains.lower()
        entries = [e for e in entries if c in e["message"].lower()]

    matched = len(entries)
    lim = max(1, min(5000, int(limit)))
    returned = entries[-lim:]
    return {
        "ok": True,
        "status": "ok",
        "target_time": now_ts,
        "total_entries": total,
        "matched": matched,
        "returned": len(returned),
        "truncated": matched > len(returned),
        "entries": returned,
    }
