"""
Serial / QEMU chardev console TargetDriver using echo-sentinel framing.

Useful for early QNX 8.0 board bring-up or headless QEMU setups before SSH is active.
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import os
import shlex
import socket
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from .driver_base import TargetDriver


class SerialTargetDriver(TargetDriver):
    """Echo-sentinel framed QNX console driver over Unix/TCP serial socket or serial device."""

    def __init__(
        self,
        endpoint: str,
        arch: str = "x86_64",
        baud: int = 115200,
    ) -> None:
        self.endpoint = endpoint
        self.arch = arch
        self.baud = baud

    def _exec_serial(self, cmd: str, timeout_s: int = 15) -> Dict[str, Any]:
        marker = f"__QAK_END_{uuid.uuid4().hex[:10]}__"
        wrapped = f"{cmd}; echo {marker}:$?\n".encode("utf-8")

        if self.endpoint.startswith("tcp://"):
            host_port = self.endpoint[6:]
            host, _, port_s = host_port.partition(":")
            port = int(port_s or 4321)
            try:
                with socket.create_connection((host, port), timeout=5) as sock:
                    sock.settimeout(float(timeout_s))
                    sock.sendall(wrapped)
                    chunks: list[bytes] = []
                    deadline = time.monotonic() + float(timeout_s)
                    marker_b = marker.encode("ascii")
                    while time.monotonic() < deadline:
                        data = sock.recv(4096)
                        if not data:
                            break
                        chunks.append(data)
                        if marker_b in b"".join(chunks):
                            break
                    raw = b"".join(chunks).decode("utf-8", "replace")
                    body, exit_code = self._strip_sentinel(raw, marker)
                    return {
                        "status": "ok" if exit_code == 0 else "error",
                        "driver": "serial",
                        "cmd": cmd,
                        "stdout": body,
                        "stderr": "",
                        "exit_code": exit_code,
                    }
            except OSError as exc:
                return {
                    "status": "unavailable",
                    "driver": "serial",
                    "fix_hint": f"Serial TCP endpoint {self.endpoint} unreachable: {exc}",
                }

        p = Path(self.endpoint)
        if not p.exists():
            return {
                "status": "unavailable",
                "driver": "serial",
                "fix_hint": f"Serial device/socket '{self.endpoint}' not found.",
            }
        try:
            fd = os.open(str(p), os.O_RDWR | os.O_NONBLOCK)
        except OSError as exc:
            return {"status": "unavailable", "driver": "serial", "fix_hint": str(exc)}
        try:
            os.write(fd, wrapped)
            buf = bytearray()
            deadline = time.monotonic() + float(timeout_s)
            marker_b = marker.encode("ascii")
            while time.monotonic() < deadline:
                try:
                    chunk = os.read(fd, 4096)
                    if chunk:
                        buf.extend(chunk)
                        if marker_b in buf:
                            break
                except BlockingIOError:
                    time.sleep(0.05)
            raw = buf.decode("utf-8", "replace")
            body, exit_code = self._strip_sentinel(raw, marker)
            return {
                "status": "ok" if exit_code == 0 else "error",
                "driver": "serial",
                "cmd": cmd,
                "stdout": body,
                "stderr": "",
                "exit_code": exit_code,
            }
        finally:
            os.close(fd)

    @staticmethod
    def _strip_sentinel(raw: str, marker: str) -> tuple[str, int]:
        lines = raw.splitlines()
        out: list[str] = []
        code = 0
        for ln in lines:
            if marker in ln:
                tail = ln.split(f"{marker}:", 1)[-1].strip()
                if tail.isdigit():
                    code = int(tail)
                break
            out.append(ln)
        return "\n".join(out).strip(), code

    def up(self) -> Dict[str, Any]:
        return self.status()

    def down(self) -> Dict[str, Any]:
        return {"status": "ok", "driver": "serial", "message": "Serial connection closed."}

    def status(self) -> Dict[str, Any]:
        res = self._exec_serial("uname -a", timeout_s=5)
        if res.get("status") == "ok":
            return {"status": "running", "driver": "serial", "endpoint": self.endpoint, "uname": res.get("stdout")}
        return res

    def deploy(self, local_path: str, remote_path: str) -> Dict[str, Any]:
        return {
            "status": "unavailable",
            "driver": "serial",
            "fix_hint": "Binary deployment over raw serial is unsupported; use SSH target or shared filesystem.",
        }

    def run_cmd(self, cmd: str, timeout_s: int = 30) -> Dict[str, Any]:
        return self._exec_serial(cmd, timeout_s=timeout_s)

    def fetch_logs(self) -> Dict[str, Any]:
        return self._exec_serial("slog2info -f -s -t", timeout_s=15)

    def get_crash(self) -> Dict[str, Any]:
        return self._exec_serial(
            f"ls -la {shlex.quote('/data/var/dumper')} 2>/dev/null || ls -la /tmp/*.core 2>/dev/null || echo no_dumps",
            timeout_s=10,
        )
