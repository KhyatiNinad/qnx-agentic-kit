"""
MCP tool handlers for Module M4 (Build/Run, Target Lifecycle, Verified Crash,
Background Runs, File Ops, and Process Control).

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from ...runtime_guard import QakToolError, check_host_path, check_remote_path
from .adapters import CCppAdapter, PythonAdapter, RustAdapter
from .crash import analyze_core_with_gdb, bounded_gunzip
from .target_drivers import ReplayDriver, SshQemuDriver, TargetDriver
from .target_drivers.serial import SerialTargetDriver
from .target_ops import (
    REMOTE_BASE,
    deploy_content_addressed,
    ensure_remote_runner,
    parse_slog2_output,
    qnx_file_get,
    qnx_file_list,
    qnx_file_put,
    qnx_process_stop,
    qnx_run_poll,
    qnx_run_start,
    qnx_run_stop,
    resolve_ssh_endpoint,
    scp_transfer,
    ssh_exec,
    validate_remote_binary_path,
)
from .target_registry import (
    list_registered_targets,
    load_registered_target,
    qnx_target_register,
    qnx_target_unregister,
    quote_argv,
    target_lock,
    target_state_dir,
)

_DRIVER_CACHE: Dict[str, TargetDriver] = {}


def _resolve_driver(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    image_dir: Optional[str] = None,
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
    serial_endpoint: Optional[str] = None,
) -> TargetDriver:
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        if fixture_dir is not None or fixtures is not None or "replay" not in _DRIVER_CACHE:
            _DRIVER_CACHE["replay"] = ReplayDriver(fixture_dir=fixture_dir, fixtures=fixtures)
        return _DRIVER_CACHE["replay"]
    if selected == "serial":
        ep = serial_endpoint or os.environ.get("QAK_SERIAL_ENDPOINT") or "tcp://127.0.0.1:4321"
        return SerialTargetDriver(endpoint=ep, arch=arch)

    cache_key = f"qemu:{arch}:{ssh_port}"
    existing = _DRIVER_CACHE.get(cache_key)
    if existing is not None and image_dir is not None:
        if str(getattr(existing, "image_dir", "")) != str(image_dir):
            try:
                existing.down()
            except Exception:  # noqa: BLE001
                pass
            existing = None
    if existing is None:
        _DRIVER_CACHE[cache_key] = SshQemuDriver(
            arch=arch,
            image_dir=image_dir,
            ssh_port=ssh_port,
        )
    return _DRIVER_CACHE[cache_key]


def qnx_target_up(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    image_dir: Optional[str] = None,
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Start the QNX target (QEMU, Serial, or Replay)."""
    try:
        drv = _resolve_driver(
            driver=driver,
            arch=arch,
            image_dir=image_dir,
            fixture_dir=fixture_dir,
            fixtures=fixtures,
            ssh_port=ssh_port,
        )
        return drv.up()
    except Exception as exc:
        return {
            "status": "unavailable",
            "fix_hint": f"Target startup failed: {exc}. Verify QNX SDP and QEMU installation.",
        }


def qnx_target_down(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Stop the QNX target."""
    try:
        drv = _resolve_driver(driver=driver, arch=arch, ssh_port=ssh_port)
        return drv.down()
    except Exception as exc:
        return {"status": "unavailable", "fix_hint": f"Target shutdown failed: {exc}."}


def qnx_target_status(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    ssh_port: int = 2222,
    target: Optional[str] = None,
) -> Dict[str, Any]:
    """Query QNX target status and registered SSH/QEMU targets."""
    try:
        if target and target not in ("qemu", "default"):
            reg = load_registered_target(target)
            if reg:
                ep = resolve_ssh_endpoint(target)
                rc, out, err = ssh_exec(ep, "uname -a && ls -la /proc/dumper 2>/dev/null || true", timeout_s=10.0)
                return {
                    "ok": rc == 0,
                    "status": "running" if rc == 0 else "unreachable",
                    "name": target,
                    "kind": "ssh",
                    "arch": reg.get("arch"),
                    "host": reg.get("host"),
                    "uname": out.splitlines()[0] if out else None,
                    "dumper_running": "/proc/dumper" in out,
                    "stderr": err.strip() if rc != 0 else "",
                }
        drv = _resolve_driver(driver=driver, arch=arch, ssh_port=ssh_port)
        res = drv.status()
        res["registered_targets"] = list_registered_targets()
        return res
    except QakToolError:
        raise
    except Exception as exc:
        return {"status": "unavailable", "fix_hint": f"Target status check failed: {exc}."}


def qnx_build(
    project_dir: str,
    arch: str = "x86_64",
    mode: str = "debug",
    clean: bool = False,
    target: Optional[str] = None,
    cflags: Optional[List[str]] = None,
    ldflags: Optional[List[str]] = None,
    make_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Build or clean a QNX C/C++, Rust, or Python project with flag allowlist & structured diagnostics."""
    resolved_dir = str(check_host_path(project_dir, field="project_dir"))
    effective_arch = arch
    if target and target not in ("qemu", "default"):
        reg = load_registered_target(target)
        if reg and reg.get("arch"):
            effective_arch = reg["arch"]

    try:
        adapter = None
        for cand in (CCppAdapter(), RustAdapter(), PythonAdapter()):
            if cand.detect(resolved_dir):
                adapter = cand
                break
        if adapter is None:
            return {
                "status": "error",
                "cmd": "",
                "stdout": "",
                "stderr": f"No C/C++, Rust, or Python project detected in {resolved_dir}",
                "artifacts": [],
                "exit_code": -1,
            }
        if clean:
            return adapter.clean(resolved_dir)
        if isinstance(adapter, CCppAdapter):
            return adapter.build(
                resolved_dir,
                arch=effective_arch,
                mode=mode,
                cflags=cflags or (),
                ldflags=ldflags or (),
                make_args=make_args or (),
            )
        return adapter.build(resolved_dir, arch=effective_arch, mode=mode)
    except QakToolError:
        raise
    except Exception as exc:
        return {
            "status": "unavailable",
            "fix_hint": f"Build failed: {exc}. Source qnxsdp-env.sh and retry.",
        }


def qnx_deploy_run(
    local_path: Optional[str] = None,
    remote_path: Optional[str] = None,
    cmd: Optional[str] = None,
    timeout_s: int = 30,
    driver: Optional[str] = None,
    arch: str = "x86_64",
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
    target: Optional[str] = None,
    args: Optional[List[str]] = None,
    remote_binary: Optional[str] = None,
    run_as: Optional[str] = None,
) -> Dict[str, Any]:
    """Deploy an artifact (content-addressed when runner active) and execute it safely under timeout."""
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        drv = _resolve_driver(
            driver=driver,
            arch=arch,
            fixture_dir=fixture_dir,
            fixtures=fixtures,
            ssh_port=ssh_port,
        )
        lp = local_path or remote_binary or "/tmp/app"
        rp = remote_path or remote_binary or "/tmp/app"
        deploy_res = drv.deploy(lp, rp)
        if deploy_res.get("status") != "ok":
            return deploy_res
        run_target = cmd or (quote_argv([rp, *(args or [])]) if args else rp)
        run_res = drv.run_cmd(run_target, timeout_s=timeout_s)
        return {"status": run_res.get("status", "ok"), "deploy": deploy_res, "run": run_res}

    # Bounded qnx_kit_run path when structured args, remote_binary, or registered target are used
    if args is not None or remote_binary is not None or (target and target not in ("qemu", "default")):
        ep = resolve_ssh_endpoint(target or "qemu", ssh_port=ssh_port, arch=arch)
        run_id = f"r-{uuid.uuid4().hex[:12]}"
        with target_lock(ep["name"], exclusive=False):
            runner = ensure_remote_runner(ep)
            if remote_binary:
                prog = validate_remote_binary_path(remote_binary)
                dep = {"snapshot": None, "sha256": None, "build_id": None, "remote_path": prog}
                is_remote = True
            else:
                if not local_path:
                    raise QakToolError("invalid_argument", "Provide `local_path` or `remote_binary`.")
                local_bin = check_host_path(local_path, field="local_path", must_exist=True)
                dep = deploy_content_addressed(ep, local_bin, run_id)
                prog = dep["remote_path"]
                is_remote = False

            run_dir = f"{REMOTE_BASE}/runs/{run_id}"
            ssh_exec(ep, f"mkdir -p {run_dir}", timeout_s=10.0)
            runner_argv = [
                runner,
                "-t", str(int(timeout_s) * 1000),
                "-m", str(1 << 20),
                "-w", "5000",
                "-R", run_dir,
                "-S",
            ]
            effective_run_as = run_as or os.environ.get("QAK_RUN_AS")
            if effective_run_as:
                runner_argv.extend(["-u", effective_run_as])
            runner_argv.extend(["--", prog, *(args or [])])

            _, out, err = ssh_exec(ep, quote_argv(runner_argv), timeout_s=float(timeout_s) + 15.0)
            parsed: Dict[str, Any] = {}
            for ln in reversed(out.splitlines()):
                if ln.strip().startswith("{"):
                    parsed = json.loads(ln.strip())
                    break
            if not parsed:
                raise QakToolError("runner_failed", "No JSON output from qnx_kit_run.", details={"stderr": err})

            rec = {
                "run_id": run_id,
                "target": ep["name"],
                "arch": ep["arch"],
                "remote_binary": is_remote,
                "remote_path": prog,
                "binary_snapshot": dep["snapshot"],
                "binary_sha256": dep["sha256"],
                "build_id": dep["build_id"],
                "pid": parsed.get("pid"),
                "core_path": parsed.get("core_path"),
                "outcome": parsed.get("outcome"),
            }
            rec_path = target_state_dir(ep["name"]) / "runs" / run_id / "record.json"
            rec_path.parent.mkdir(parents=True, exist_ok=True)
            rec_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
            parsed.update({"run_id": run_id, "target": ep["name"], "status": "ok" if parsed.get("ok") else "error"})
            return parsed

    try:
        if not local_path or not remote_path:
            raise QakToolError("invalid_argument", "Provide local_path and remote_path.")
        check_host_path(local_path, field="local_path")
        check_remote_path(remote_path, field="remote_path")
        drv = _resolve_driver(
            driver=driver,
            arch=arch,
            fixture_dir=fixture_dir,
            fixtures=fixtures,
            ssh_port=ssh_port,
        )
        deploy_res = drv.deploy(local_path, remote_path)
        if deploy_res.get("status") != "ok":
            return deploy_res
        run_target = cmd or remote_path
        run_res = drv.run_cmd(run_target, timeout_s=timeout_s)
        return {"status": run_res.get("status", "ok"), "deploy": deploy_res, "run": run_res}
    except QakToolError:
        raise
    except Exception as exc:
        return {
            "status": "unavailable",
            "fix_hint": f"Deploy/run failed: {exc}. Verify target connectivity and SSH/QEMU.",
        }


def qnx_get_crash(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
    target: Optional[str] = None,
    run_id: Optional[str] = None,
    core_path: Optional[str] = None,
    binary: Optional[str] = None,
    max_frames: int = 32,
    locals_frames: int = 3,
    max_core_mb: int = 512,
) -> Dict[str, Any]:
    """Retrieve crash/core dump information; verifies provenance & extracts GDB/MI2 backtrace when run_id/core_path given."""
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        drv = _resolve_driver(driver=driver, arch=arch, fixture_dir=fixture_dir, fixtures=fixtures, ssh_port=ssh_port)
        return drv.get_crash()

    if run_id or core_path:
        ep = resolve_ssh_endpoint(target or "qemu", ssh_port=ssh_port, arch=arch)
        expected_paths: tuple[str, ...] = ()
        expected_pid: Optional[int] = None
        if run_id:
            rec_file = target_state_dir(ep["name"]) / "runs" / run_id / "record.json"
            if not rec_file.is_file():
                raise QakToolError("core_not_found", f"No recorded run {run_id!r} for target {ep['name']!r}.")
            rec = json.loads(rec_file.read_text(encoding="utf-8"))
            remote_core = rec.get("core_path")
            if not remote_core:
                raise QakToolError("core_not_found", f"Run {run_id!r} did not record a core file.")
            expected_paths = (rec["remote_path"],) if rec.get("remote_path") else ()
            expected_pid = rec.get("pid")
            local_bin = Path(binary) if binary else Path(rec["binary_snapshot"])
            local_bin = check_host_path(str(local_bin), field="binary", must_exist=True)
        else:
            if not binary:
                raise QakToolError("invalid_argument", "Provide `binary` alongside `core_path`.")
            remote_core = check_remote_path(str(core_path), field="core_path")
            local_bin = check_host_path(binary, field="binary", must_exist=True)

        dl_dir = target_state_dir(ep["name"]) / "cores" / uuid.uuid4().hex[:10]
        dl_dir.mkdir(parents=True, exist_ok=True)
        local_core = dl_dir / os.path.basename(remote_core)
        with target_lock(ep["name"], exclusive=False):
            scp_transfer(ep, f"{ep['user']}@{ep['host']}:{remote_core}", str(local_core), timeout_s=180.0)
        limit = int(max_core_mb) << 20
        if local_core.stat().st_size > limit:
            raise QakToolError("core_too_large", f"Core exceeds max_core_mb={max_core_mb}.")
        if local_core.suffix == ".gz":
            local_core = bounded_gunzip(local_core, limit)
        return analyze_core_with_gdb(
            core_path=local_core,
            binary_path=local_bin,
            arch=ep["arch"],
            expected_remote_paths=expected_paths,
            expected_pid=expected_pid,
            max_frames=max_frames,
            locals_frames=locals_frames,
        )

    try:
        drv = _resolve_driver(driver=driver, arch=arch, fixture_dir=fixture_dir, fixtures=fixtures, ssh_port=ssh_port)
        return drv.get_crash()
    except Exception as exc:
        return {"status": "unavailable", "fix_hint": f"Crash retrieval failed: {exc}."}


def qnx_logs(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
    target: Optional[str] = None,
    process: Optional[str] = None,
    min_severity: Optional[str] = None,
    contains: Optional[str] = None,
    since_s: Optional[float] = None,
    limit: int = 200,
) -> Dict[str, Any]:
    """Fetch and structure slog2/system logs from the QNX target (non-blocking)."""
    try:
        selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
        if selected != "replay" and target and target not in ("qemu", "default"):
            ep = resolve_ssh_endpoint(target, ssh_port=ssh_port, arch=arch)
            _, out, _ = ssh_exec(ep, "date +%s && slog2info -f -s -t", timeout_s=20.0)
            return parse_slog2_output(
                out,
                process=process,
                min_severity=min_severity,
                contains=contains,
                since_s=since_s,
                limit=limit,
            )

        drv = _resolve_driver(driver=driver, arch=arch, fixture_dir=fixture_dir, fixtures=fixtures, ssh_port=ssh_port)
        res = drv.fetch_logs()
        if res.get("stdout") and "entries" not in res:
            parsed = parse_slog2_output(
                res["stdout"],
                process=process,
                min_severity=min_severity,
                contains=contains,
                since_s=since_s,
                limit=limit,
            )
            res["entries"] = parsed["entries"]
            res["total_entries"] = parsed["total_entries"]
        return res
    except QakToolError:
        raise
    except Exception as exc:
        return {"status": "unavailable", "fix_hint": f"Log fetch failed: {exc}."}


__all__ = [
    "qnx_target_up",
    "qnx_target_down",
    "qnx_target_status",
    "qnx_target_register",
    "qnx_target_unregister",
    "qnx_build",
    "qnx_deploy_run",
    "qnx_run_start",
    "qnx_run_poll",
    "qnx_run_stop",
    "qnx_get_crash",
    "qnx_logs",
    "qnx_process_stop",
    "qnx_file_put",
    "qnx_file_get",
    "qnx_file_list",
]
