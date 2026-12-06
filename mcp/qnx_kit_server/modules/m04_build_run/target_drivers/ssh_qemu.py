"""
SSH/QEMU target driver for QNX 8.0 (mkqnximage + qemu-system-* + ssh/scp).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from ....job_manager import job_cancel, job_start, job_status
from ....runtime_guard import run_bounded
from ..target_ops import parse_slog2_output
from .driver_base import TargetDriver

# TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade


_ARCH_TO_QEMU_BIN = {
    "x86_64": "qemu-system-x86_64",
    "aarch64": "qemu-system-aarch64",
    "aarch64le": "qemu-system-aarch64",
    "arm64": "qemu-system-aarch64",
}

_TIMING_CAVEAT = "QEMU timing is relative only — not hardware-grade"


def _find_tool(name: str) -> Optional[str]:
    found = shutil.which(name)
    if found:
        return found
    qnx_host = os.environ.get("QNX_HOST")
    if qnx_host:
        for ext in ("", ".exe"):
            candidate = Path(qnx_host) / "usr" / "bin" / f"{name}{ext}"
            if candidate.is_file():
                return str(candidate)
    return None


def _unavailable(missing: str, fix_hint: str) -> Dict[str, Any]:
    return {
        "status": "unavailable",
        "driver": "ssh_qemu",
        "missing": missing,
        "fix_hint": fix_hint,
        "timing_caveat": _TIMING_CAVEAT,
    }


class SshQemuDriver(TargetDriver):
    """TargetDriver wrapping mkqnximage, qemu-system-*, ssh, and scp."""

    def __init__(
        self,
        arch: str = "x86_64",
        image_dir: Optional[str] = None,
        ssh_host: str = "127.0.0.1",
        ssh_port: int = 2222,
        ssh_user: str = "qnxuser",
        ssh_key: Optional[str] = None,
    ) -> None:
        self.arch = arch
        self.image_dir = Path(image_dir) if image_dir else (Path.home() / ".qnx_kit" / "images" / arch)
        self.ssh_host = ssh_host
        self.ssh_port = ssh_port
        self.ssh_user = ssh_user
        self.ssh_key = ssh_key
        self._job_id: Optional[str] = None

    def _qemu_bin(self) -> Optional[str]:
        bin_name = _ARCH_TO_QEMU_BIN.get(self.arch.lower(), f"qemu-system-{self.arch}")
        return _find_tool(bin_name)

    def _ssh_base_args(self, for_scp: bool = False) -> List[str]:
        port_flag = "-P" if for_scp else "-p"
        args = [
            port_flag,
            str(self.ssh_port),
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-o",
            "UserKnownHostsFile=~/.ssh/qnx_known_hosts",
            "-o",
            "ConnectTimeout=5",
        ]
        if self.ssh_key:
            args.extend(["-i", self.ssh_key])
        return args

    def _run_local(self, cmd: List[str], timeout_s: int = 30) -> Dict[str, Any]:
        try:
            res = run_bounded(cmd, timeout_s=float(timeout_s))
            stdout = res.stdout.decode("utf-8", "replace")
            stderr = res.stderr.decode("utf-8", "replace")
            if res.cancelled:
                stderr = (stderr + "\nCancelled by client.").strip()
            elif res.timed_out:
                stderr = (stderr + f"\nCommand timed out after {timeout_s}s").strip()
            return {
                "status": "ok" if (res.returncode == 0 and not res.timed_out and not res.cancelled) else "error",
                "cmd": " ".join(cmd),
                "stdout": stdout,
                "stderr": stderr,
                "exit_code": -1 if (res.timed_out or res.cancelled) else (res.returncode if res.returncode is not None else -1),
                "timed_out": res.timed_out,
                "cancelled": res.cancelled,
                "timing_caveat": _TIMING_CAVEAT,
            }
        except OSError as exc:
            return {
                "status": "error",
                "cmd": " ".join(cmd),
                "stdout": "",
                "stderr": str(exc),
                "exit_code": -1,
                "timing_caveat": _TIMING_CAVEAT,
            }

    def up(self) -> Dict[str, Any]:
        qemu_bin = self._qemu_bin()
        if not qemu_bin:
            expected = _ARCH_TO_QEMU_BIN.get(self.arch.lower(), f"qemu-system-{self.arch}")
            return _unavailable(
                expected,
                f"Install QEMU ({expected}) and ensure it is in PATH.",
            )

        if self._job_id:
            st = job_status(self._job_id)
            if st.get("status") == "running":
                return {
                    "status": "running",
                    "driver": "ssh_qemu",
                    "arch": self.arch,
                    "job_id": self._job_id,
                    "ssh_port": self.ssh_port,
                    "timing_caveat": _TIMING_CAVEAT,
                }

        self.image_dir.mkdir(parents=True, exist_ok=True)
        disk_image = self.image_dir / "output" / "disk-qemu.vmdk"
        ifs_image = self.image_dir / "output" / "ifs.bin"

        if not disk_image.exists() and not ifs_image.exists():
            mkqnximage = _find_tool("mkqnximage")
            if not mkqnximage:
                return _unavailable(
                    "mkqnximage",
                    "Source QNX SDP 8.0 (qnxsdp-env.sh) so `mkqnximage` is available to build a QEMU image.",
                )
            mk_res = self._run_local(
                [mkqnximage, f"--arch={self.arch}", "--type=qemu", "--noprompt"],
                timeout_s=180,
            )
            if mk_res["exit_code"] != 0:
                return mk_res

        ram_mb = os.environ.get("QNX_QEMU_RAM_MB", "4096")
        qemu_cmd = [
            qemu_bin,
            "-nographic",
            "-m",
            str(ram_mb),
            "-netdev",
            f"user,id=net0,hostfwd=tcp::{self.ssh_port}-:22",
            "-device",
            "e1000,netdev=net0",
        ]
        if os.path.exists("/dev/kvm") and os.access("/dev/kvm", os.R_OK | os.W_OK):
            qemu_cmd.append("-enable-kvm")
        if disk_image.exists():
            qemu_cmd.extend(["-hda", str(disk_image)])
        elif ifs_image.exists():
            qemu_cmd.extend(["-kernel", str(ifs_image)])

        self._job_id = job_start(qemu_cmd, cwd=str(self.image_dir))
        return {
            "status": "running",
            "driver": "ssh_qemu",
            "arch": self.arch,
            "job_id": self._job_id,
            "ssh_port": self.ssh_port,
            "timing_caveat": _TIMING_CAVEAT,
        }

    def down(self) -> Dict[str, Any]:
        if not self._job_id:
            return {
                "status": "stopped",
                "driver": "ssh_qemu",
                "message": "No active QEMU job.",
                "timing_caveat": _TIMING_CAVEAT,
            }
        res = job_cancel(self._job_id)
        return {
            "status": "stopped",
            "driver": "ssh_qemu",
            "job_id": self._job_id,
            "job": res,
            "timing_caveat": _TIMING_CAVEAT,
        }

    def status(self) -> Dict[str, Any]:
        qemu_bin = self._qemu_bin()
        if not qemu_bin:
            expected = _ARCH_TO_QEMU_BIN.get(self.arch.lower(), f"qemu-system-{self.arch}")
            return _unavailable(
                expected,
                f"Install QEMU ({expected}) and ensure it is in PATH.",
            )

        if not self._job_id:
            return {
                "status": "stopped",
                "driver": "ssh_qemu",
                "arch": self.arch,
                "ssh_port": self.ssh_port,
                "timing_caveat": _TIMING_CAVEAT,
            }
        st = job_status(self._job_id)
        return {
            "status": st.get("status", "unknown"),
            "driver": "ssh_qemu",
            "arch": self.arch,
            "job_id": self._job_id,
            "ssh_port": self.ssh_port,
            "job": st,
            "timing_caveat": _TIMING_CAVEAT,
        }

    def deploy(self, local_path: str, remote_path: str) -> Dict[str, Any]:
        scp_bin = _find_tool("scp")
        if not scp_bin:
            return _unavailable("scp", "Install OpenSSH client (`scp`) and ensure it is in PATH.")
        if not Path(local_path).exists():
            return {
                "status": "error",
                "driver": "ssh_qemu",
                "stderr": f"Local path not found: {local_path}",
                "exit_code": -1,
                "timing_caveat": _TIMING_CAVEAT,
            }
        target = f"{self.ssh_user}@{self.ssh_host}:{remote_path}"
        cmd = [scp_bin, *self._ssh_base_args(for_scp=True), local_path, target]
        res = self._run_local(cmd, timeout_s=60)
        res["local_path"] = local_path
        res["remote_path"] = remote_path
        return res

    def run_cmd(self, cmd: str, timeout_s: int = 30) -> Dict[str, Any]:
        ssh_bin = _find_tool("ssh")
        if not ssh_bin:
            return _unavailable("ssh", "Install OpenSSH client (`ssh`) and ensure it is in PATH.")
        target = f"{self.ssh_user}@{self.ssh_host}"
        full_cmd = [ssh_bin, *self._ssh_base_args(for_scp=False), target, cmd]
        return self._run_local(full_cmd, timeout_s=timeout_s)

    def fetch_logs(self) -> Dict[str, Any]:
        res = self.run_cmd("date +%s && slog2info -f -s -t 2>/dev/null || cat /var/log/slog2 2>/dev/null || echo ''")
        if res.get("status") == "ok" and res.get("stdout"):
            parsed = parse_slog2_output(res["stdout"])
            res["entries"] = parsed["entries"]
            res["total_entries"] = parsed["total_entries"]
            res["matched"] = parsed["matched"]
            res["returned"] = parsed["returned"]
        return res

    def get_crash(self) -> Dict[str, Any]:
        return self.run_cmd(
            "ls -la /data/var/dumper 2>/dev/null || ls -la /var/dumps 2>/dev/null || ls -la /tmp/*.core 2>/dev/null || echo 'no_dumps'"
        )
