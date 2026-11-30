"""
MCP tool handlers for Module M4 (Build/Run).

Provides `qnx_target_up`, `qnx_target_down`, `qnx_target_status`,
`qnx_build`, `qnx_deploy_run`, `qnx_get_crash`, and `qnx_logs`.
Never raises on missing SDP/QEMU — returns {status: "unavailable", fix_hint: ...}.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

from .adapters import CCppAdapter, PythonAdapter, RustAdapter
from .target_drivers import ReplayDriver, SshQemuDriver, TargetDriver

_DRIVER_CACHE: Dict[str, TargetDriver] = {}


def _resolve_driver(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    image_dir: Optional[str] = None,
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
) -> TargetDriver:
    selected = (driver or os.environ.get("QNX_TARGET_DRIVER") or "qemu").lower()
    if selected == "replay":
        if fixture_dir is not None or fixtures is not None or "replay" not in _DRIVER_CACHE:
            _DRIVER_CACHE["replay"] = ReplayDriver(fixture_dir=fixture_dir, fixtures=fixtures)
        return _DRIVER_CACHE["replay"]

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
    """Start the QNX target (QEMU or Replay)."""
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
        return {
            "status": "unavailable",
            "fix_hint": f"Target shutdown failed: {exc}.",
        }


def qnx_target_status(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Query QNX target status."""
    try:
        drv = _resolve_driver(driver=driver, arch=arch, ssh_port=ssh_port)
        return drv.status()
    except Exception as exc:
        return {
            "status": "unavailable",
            "fix_hint": f"Target status check failed: {exc}.",
        }


def qnx_build(
    project_dir: str,
    arch: str = "x86_64",
    mode: str = "debug",
    clean: bool = False,
) -> Dict[str, Any]:
    """Build or clean a QNX C/C++, Rust, or Python project."""
    try:
        adapter = None
        for cand in (CCppAdapter(), RustAdapter(), PythonAdapter()):
            if cand.detect(project_dir):
                adapter = cand
                break
        if adapter is None:
            return {
                "status": "error",
                "cmd": "",
                "stdout": "",
                "stderr": f"No C/C++, Rust, or Python project detected in {project_dir}",
                "artifacts": [],
                "exit_code": -1,
            }
        if clean:
            return adapter.clean(project_dir)
        return adapter.build(project_dir, arch=arch, mode=mode)
    except Exception as exc:
        return {
            "status": "unavailable",
            "fix_hint": f"Build failed: {exc}. Source qnxsdp-env.sh and retry.",
        }


def qnx_deploy_run(
    local_path: str,
    remote_path: str,
    cmd: Optional[str] = None,
    timeout_s: int = 30,
    driver: Optional[str] = None,
    arch: str = "x86_64",
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Deploy an artifact to the QNX target and optionally execute a command."""
    try:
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
        return {
            "status": run_res.get("status", "ok"),
            "deploy": deploy_res,
            "run": run_res,
        }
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
) -> Dict[str, Any]:
    """Retrieve crash/core dump information from the QNX target."""
    try:
        drv = _resolve_driver(
            driver=driver,
            arch=arch,
            fixture_dir=fixture_dir,
            fixtures=fixtures,
            ssh_port=ssh_port,
        )
        return drv.get_crash()
    except Exception as exc:
        return {
            "status": "unavailable",
            "fix_hint": f"Crash retrieval failed: {exc}.",
        }


def qnx_logs(
    driver: Optional[str] = None,
    arch: str = "x86_64",
    fixture_dir: Optional[str] = None,
    fixtures: Optional[Dict[str, Any]] = None,
    ssh_port: int = 2222,
) -> Dict[str, Any]:
    """Fetch slog2/system logs from the QNX target."""
    try:
        drv = _resolve_driver(
            driver=driver,
            arch=arch,
            fixture_dir=fixture_dir,
            fixtures=fixtures,
            ssh_port=ssh_port,
        )
        return drv.fetch_logs()
    except Exception as exc:
        return {
            "status": "unavailable",
            "fix_hint": f"Log fetch failed: {exc}.",
        }
