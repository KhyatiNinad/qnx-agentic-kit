"""
C/C++ build adapter for QNX 8.0 (qcc/q++, cmake with QNX toolchain, make).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


_ARCH_TO_QCC_TARGET = {
    "x86_64": "gcc_ntox86_64",
    "aarch64": "gcc_ntoaarch64le",
    "aarch64le": "gcc_ntoaarch64le",
    "arm64": "gcc_ntoaarch64le",
}


def _find_qnx_compiler(prefer_cpp: bool = False) -> Optional[str]:
    candidates = ["q++", "qcc"] if prefer_cpp else ["qcc", "q++"]
    for name in candidates:
        found = shutil.which(name)
        if found:
            return found
    qnx_host = os.environ.get("QNX_HOST")
    if qnx_host:
        for name in candidates:
            for ext in ("", ".exe"):
                candidate = Path(qnx_host) / "usr" / "bin" / f"{name}{ext}"
                if candidate.is_file():
                    return str(candidate)
    return None


def _run_build_cmd(cmd: List[str], cwd: Path) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "cmd": " ".join(cmd),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "exit_code": proc.returncode,
        }
    except OSError as exc:
        return {
            "status": "error",
            "cmd": " ".join(cmd),
            "stdout": "",
            "stderr": str(exc),
            "exit_code": -1,
        }


def _collect_artifacts(root: Path) -> List[str]:
    artifacts: List[str] = []
    if not root.exists():
        return artifacts
    for entry in root.rglob("*"):
        if not entry.is_file():
            continue
        if entry.suffix in {".o", ".a", ".so", ".elf", ".bin", ".ifs"} or (
            entry.suffix == "" and os.access(entry, os.X_OK)
        ):
            artifacts.append(str(entry))
    return sorted(artifacts)


class CCppAdapter:
    """LanguageAdapter for QNX C/C++ projects using qcc/q++, cmake, or make."""

    def detect(self, project_dir: str) -> bool:
        root = Path(project_dir)
        if not root.is_dir():
            return False
        markers = ("CMakeLists.txt", "Makefile", "makefile", "GNUmakefile")
        if any((root / m).is_file() for m in markers):
            return True
        for ext in ("*.c", "*.cpp", "*.cc", "*.cxx"):
            if any(root.glob(ext)):
                return True
        return False

    def build(
        self,
        project_dir: str,
        arch: str = "x86_64",
        mode: str = "debug",
    ) -> Dict[str, Any]:
        root = Path(project_dir)
        if not root.is_dir():
            return {
                "status": "error",
                "cmd": "",
                "stdout": "",
                "stderr": f"Project directory does not exist: {project_dir}",
                "artifacts": [],
                "exit_code": -1,
            }

        if (root / "CMakeLists.txt").is_file():
            return self._build_cmake(root, arch=arch, mode=mode)
        if any((root / m).is_file() for m in ("Makefile", "makefile", "GNUmakefile")):
            return self._build_make(root, arch=arch, mode=mode)
        return self._build_qcc_direct(root, arch=arch, mode=mode)

    def _build_cmake(self, root: Path, arch: str, mode: str) -> Dict[str, Any]:
        cmake_bin = shutil.which("cmake")
        if not cmake_bin:
            return {
                "status": "unavailable",
                "cmd": "cmake",
                "stdout": "",
                "stderr": "cmake executable not found in PATH.",
                "artifacts": [],
                "exit_code": None,
                "fix_hint": "Install CMake and ensure `cmake` is in PATH, then source qnxsdp-env.sh.",
            }

        qcc_bin = _find_qnx_compiler(prefer_cpp=False)
        if not qcc_bin:
            return {
                "status": "unavailable",
                "cmd": "cmake",
                "stdout": "",
                "stderr": "QNX compiler (qcc) not found.",
                "artifacts": [],
                "exit_code": None,
                "fix_hint": "Source QNX SDP 8.0 environment (e.g. `source ~/qnx800/qnxsdp-env.sh`).",
            }

        build_type = "Release" if mode.lower() == "release" else "Debug"
        build_dir = root / f"build-qnx-{arch}-{mode.lower()}"
        configure_cmd = [
            cmake_bin,
            "-S",
            str(root),
            "-B",
            str(build_dir),
            f"-DCMAKE_BUILD_TYPE={build_type}",
            "-DCMAKE_SYSTEM_NAME=QNX",
            f"-DCMAKE_C_COMPILER={qcc_bin}",
        ]
        qpp_bin = _find_qnx_compiler(prefer_cpp=True)
        if qpp_bin:
            configure_cmd.append(f"-DCMAKE_CXX_COMPILER={qpp_bin}")

        toolchain_file = os.environ.get("QNX_CMAKE_TOOLCHAIN")
        if toolchain_file and Path(toolchain_file).is_file():
            configure_cmd.append(f"-DCMAKE_TOOLCHAIN_FILE={toolchain_file}")

        cfg_res = _run_build_cmd(configure_cmd, root)
        if cfg_res["exit_code"] != 0:
            cfg_res["artifacts"] = []
            return cfg_res

        build_cmd = [cmake_bin, "--build", str(build_dir)]
        bld_res = _run_build_cmd(build_cmd, root)
        bld_res["cmd"] = f"{cfg_res['cmd']} && {bld_res['cmd']}"
        bld_res["stdout"] = (cfg_res["stdout"] + "\n" + bld_res["stdout"]).strip()
        bld_res["stderr"] = (cfg_res["stderr"] + "\n" + bld_res["stderr"]).strip()
        bld_res["artifacts"] = _collect_artifacts(build_dir)
        return bld_res

    def _build_make(self, root: Path, arch: str, mode: str) -> Dict[str, Any]:
        make_bin = shutil.which("make")
        if not make_bin:
            return {
                "status": "unavailable",
                "cmd": "make",
                "stdout": "",
                "stderr": "make executable not found in PATH.",
                "artifacts": [],
                "exit_code": None,
                "fix_hint": "Install GNU make / QNX SDP host tools and source qnxsdp-env.sh.",
            }

        qcc_bin = _find_qnx_compiler(prefer_cpp=False)
        if not qcc_bin:
            return {
                "status": "unavailable",
                "cmd": "make",
                "stdout": "",
                "stderr": "QNX compiler (qcc) not found.",
                "artifacts": [],
                "exit_code": None,
                "fix_hint": "Source QNX SDP 8.0 environment (e.g. `source ~/qnx800/qnxsdp-env.sh`).",
            }

        cmd = [make_bin, f"ARCH={arch}", f"VARIANT={mode.lower()}"]
        res = _run_build_cmd(cmd, root)
        res["artifacts"] = _collect_artifacts(root)
        return res

    def _build_qcc_direct(self, root: Path, arch: str, mode: str) -> Dict[str, Any]:
        c_files = sorted(root.glob("*.c"))
        cpp_files = sorted(
            list(root.glob("*.cpp")) + list(root.glob("*.cc")) + list(root.glob("*.cxx"))
        )
        sources = c_files + cpp_files
        if not sources:
            return {
                "status": "error",
                "cmd": "",
                "stdout": "",
                "stderr": f"No C/C++ sources or build files found in {root}",
                "artifacts": [],
                "exit_code": -1,
            }

        use_cpp = bool(cpp_files)
        compiler = _find_qnx_compiler(prefer_cpp=use_cpp)
        if not compiler:
            return {
                "status": "unavailable",
                "cmd": "q++" if use_cpp else "qcc",
                "stdout": "",
                "stderr": "QNX compiler (qcc/q++) not found.",
                "artifacts": [],
                "exit_code": None,
                "fix_hint": "Source QNX SDP 8.0 environment (e.g. `source ~/qnx800/qnxsdp-env.sh`).",
            }

        target = _ARCH_TO_QCC_TARGET.get(arch.lower(), "gcc_ntox86_64")
        opt_flag = "-O2" if mode.lower() == "release" else "-g"
        out_path = root / f"{root.name}_{arch}"
        cmd = [
            compiler,
            f"-V{target}",
            opt_flag,
            *[str(s) for s in sources],
            "-o",
            str(out_path),
        ]
        res = _run_build_cmd(cmd, root)
        res["artifacts"] = [str(out_path)] if res["exit_code"] == 0 and out_path.exists() else []
        return res

    def clean(self, project_dir: str) -> Dict[str, Any]:
        root = Path(project_dir)
        if not root.is_dir():
            return {
                "status": "error",
                "cmd": "",
                "stdout": "",
                "stderr": f"Project directory does not exist: {project_dir}",
                "artifacts": [],
                "exit_code": -1,
            }

        if (root / "CMakeLists.txt").is_file():
            cmake_bin = shutil.which("cmake")
            if not cmake_bin:
                return {
                    "status": "unavailable",
                    "cmd": "cmake",
                    "stdout": "",
                    "stderr": "cmake executable not found in PATH.",
                    "artifacts": [],
                    "exit_code": None,
                    "fix_hint": "Install CMake and ensure `cmake` is in PATH.",
                }
            removed: List[str] = []
            for build_dir in root.glob("build-qnx-*"):
                if build_dir.is_dir():
                    shutil.rmtree(build_dir, ignore_errors=True)
                    removed.append(str(build_dir))
            return {
                "status": "ok",
                "cmd": "rm -rf build-qnx-*",
                "stdout": f"Cleaned {len(removed)} CMake build directory(ies).",
                "stderr": "",
                "artifacts": removed,
                "exit_code": 0,
            }

        if any((root / m).is_file() for m in ("Makefile", "makefile", "GNUmakefile")):
            make_bin = shutil.which("make")
            if not make_bin:
                return {
                    "status": "unavailable",
                    "cmd": "make clean",
                    "stdout": "",
                    "stderr": "make executable not found in PATH.",
                    "artifacts": [],
                    "exit_code": None,
                    "fix_hint": "Install GNU make and ensure `make` is in PATH.",
                }
            res = _run_build_cmd([make_bin, "clean"], root)
            res["artifacts"] = []
            return res

        return {
            "status": "ok",
            "cmd": "",
            "stdout": "Nothing to clean.",
            "stderr": "",
            "artifacts": [],
            "exit_code": 0,
        }
