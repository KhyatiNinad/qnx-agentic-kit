"""
Rust build adapter for QNX 8.0 (`cargo build` / `cargo clean` with QNX targets).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List


_ARCH_TO_RUST_TARGET = {
    "x86_64": "x86_64-pc-nto-qnx710",
    "aarch64": "aarch64-unknown-nto-qnx710",
    "aarch64le": "aarch64-unknown-nto-qnx710",
    "arm64": "aarch64-unknown-nto-qnx710",
}


class RustAdapter:
    """LanguageAdapter for Cargo / Rust projects targeting QNX or host."""

    def detect(self, project_dir: str) -> bool:
        return (Path(project_dir) / "Cargo.toml").is_file()

    def build(self, project_dir: str, arch: str = "x86_64", mode: str = "debug") -> Dict[str, Any]:
        root = Path(project_dir)
        cargo = shutil.which("cargo")
        if not cargo:
            return {
                "status": "unavailable",
                "cmd": "cargo build",
                "stdout": "",
                "stderr": "",
                "artifacts": [],
                "exit_code": -1,
                "fix_hint": "Install Rust toolchain (rustup/cargo) and QNX target.",
            }

        cmd: List[str] = [cargo, "build"]
        if mode == "release":
            cmd.append("--release")
        target = _ARCH_TO_RUST_TARGET.get(arch)
        if target:
            cmd.extend(["--target", target])

        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=300, check=False)
        target_dir = root / "target" / (target or "") / ("release" if mode == "release" else "debug")
        artifacts: List[str] = []
        if target_dir.is_dir():
            for p in sorted(target_dir.iterdir()):
                if p.is_file() and (p.suffix in {".rlib", ".so", ".a"} or "." not in p.name):
                    artifacts.append(str(p))

        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "cmd": " ".join(cmd),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "artifacts": artifacts,
            "exit_code": proc.returncode,
        }

    def clean(self, project_dir: str) -> Dict[str, Any]:
        cargo = shutil.which("cargo")
        if not cargo:
            return {"status": "unavailable", "fix_hint": "cargo not installed"}
        proc = subprocess.run([cargo, "clean"], cwd=str(project_dir), capture_output=True, text=True, timeout=120, check=False)
        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "cmd": "cargo clean",
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "exit_code": proc.returncode,
        }
