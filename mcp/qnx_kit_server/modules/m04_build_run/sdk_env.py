"""
QNX SDP 8.0 environment resolution, structured compiler diagnostics parser,
QNX CMake toolchain generator, and target runner builder (`qnx_kit_run.c`).

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ...runtime_guard import QakToolError, run_bounded

ARCH_MAP: Dict[str, Tuple[str, str, str]] = {
    "x86_64": ("gcc_ntox86_64", "ntox86_64", "x86_64"),
    "aarch64le": ("gcc_ntoaarch64le", "ntoaarch64", "aarch64"),
    "aarch64": ("gcc_ntoaarch64le", "ntoaarch64", "aarch64"),
    "arm64": ("gcc_ntoaarch64le", "ntoaarch64", "aarch64"),
}

_ENV_CACHE: Dict[str, Dict[str, str]] = {}
_ENV_LOCK = threading.Lock()


def normalize_arch(arch: str) -> str:
    key = (arch or "x86_64").strip().lower()
    if key not in ARCH_MAP:
        raise QakToolError(
            "invalid_argument",
            f"Unsupported QNX architecture: {arch!r}",
            hint=f"Use one of {sorted(ARCH_MAP.keys())}.",
        )
    return "aarch64le" if key in ("aarch64", "arm64", "aarch64le") else "x86_64"


def state_root() -> Path:
    custom = os.environ.get("QAK_STATE_DIR") or os.environ.get("QNX_KIT_STATE_DIR")
    base = Path(custom) if custom else (Path.home() / ".qnx_kit" / "state")
    base.mkdir(parents=True, exist_ok=True)
    return base


def targets_root() -> Path:
    custom = os.environ.get("QAK_TARGETS_DIR") or os.environ.get("QNX_KIT_TARGETS_DIR")
    base = Path(custom) if custom else (Path.home() / ".qnx_kit" / "targets")
    base.mkdir(parents=True, exist_ok=True)
    return base


def resolve_sdp_env(sdp_script: Optional[str] = None) -> Dict[str, str]:
    """Return environment dict with QNX_HOST and QNX_TARGET, auto-sourcing qnxsdp-env.sh if needed."""
    if os.environ.get("QNX_HOST") and os.environ.get("QNX_TARGET"):
        return dict(os.environ)

    script = sdp_script or os.environ.get("QAK_SDP_ENV") or os.environ.get("QNX_MCP_SDP_ENV")
    if not script:
        candidate = Path.home() / "qnx800" / "qnxsdp-env.sh"
        if candidate.is_file():
            script = str(candidate)

    if not script or not Path(script).is_file():
        raise QakToolError(
            "sdk_missing",
            "QNX SDP 8.0 environment is not loaded (QNX_HOST/QNX_TARGET unset).",
            hint="Source ~/qnx800/qnxsdp-env.sh or set QAK_SDP_ENV to its path.",
        )

    with _ENV_LOCK:
        if script in _ENV_CACHE:
            return dict(_ENV_CACHE[script])
        bash_bin = shutil.which("bash")
        if not bash_bin:
            raise QakToolError("sdk_missing", "bash is required to source qnxsdp-env.sh.")
        res = run_bounded(
            [bash_bin, "-c", 'source "$1" >/dev/null 2>&1 || exit 97; env -0', "qak-sdp", script],
            timeout_s=30.0,
        )
        if res.returncode != 0:
            raise QakToolError(
                "sdk_missing",
                f"Failed to source {script}.",
                details={"stderr": res.stderr.decode("utf-8", "replace")[-600:]},
            )
        parsed: Dict[str, str] = {}
        for item in res.stdout.decode("utf-8", "replace").split("\0"):
            if "=" in item:
                k, v = item.split("=", 1)
                parsed[k] = v
        if not parsed.get("QNX_HOST") or not parsed.get("QNX_TARGET"):
            raise QakToolError("sdk_missing", f"QNX_HOST/QNX_TARGET missing after sourcing {script}.")
        _ENV_CACHE[script] = parsed
        return dict(parsed)


def find_sdp_tool(name: str, env: Optional[Dict[str, str]] = None) -> Optional[str]:
    search_env = env or os.environ
    found = shutil.which(name, path=search_env.get("PATH"))
    if found:
        return found
    qnx_host = search_env.get("QNX_HOST")
    if qnx_host:
        for ext in ("", ".exe"):
            cand = Path(qnx_host) / "usr" / "bin" / f"{name}{ext}"
            if cand.is_file():
                return str(cand)
    return None


def ensure_cmake_toolchain(arch: str, env: Dict[str, str]) -> Path:
    """Return QNX_CMAKE_TOOLCHAIN if configured, else generate a deterministic toolchain file."""
    explicit = os.environ.get("QNX_CMAKE_TOOLCHAIN")
    if explicit and Path(explicit).is_file():
        return Path(explicit)

    norm = normalize_arch(arch)
    variant, _, proc = ARCH_MAP[norm]
    tc_dir = state_root() / "toolchains"
    tc_dir.mkdir(parents=True, exist_ok=True)
    tc_file = tc_dir / f"qnx8-{norm}.cmake"
    qcc_bin = find_sdp_tool("qcc", env) or "qcc"
    qpp_bin = find_sdp_tool("q++", env) or "q++"
    content = (
        f"set(CMAKE_SYSTEM_NAME QNX)\n"
        f"set(CMAKE_SYSTEM_PROCESSOR {proc})\n"
        f"set(CMAKE_C_COMPILER \"{qcc_bin}\")\n"
        f"set(CMAKE_CXX_COMPILER \"{qpp_bin}\")\n"
        f"set(CMAKE_C_FLAGS_INIT \"-V{variant}\")\n"
        f"set(CMAKE_CXX_FLAGS_INIT \"-V{variant}\")\n"
        f"set(CMAKE_SYSROOT \"$ENV{{QNX_TARGET}}/{norm}\")\n"
    )
    if not tc_file.is_file() or tc_file.read_text(encoding="utf-8") != content:
        tc_file.write_text(content, encoding="utf-8")
    return tc_file


def runner_source_path() -> Path:
    return Path(__file__).with_name("runner") / "qnx_kit_run.c"


def build_target_runner(arch: str = "x86_64") -> Tuple[Path, str]:
    """Compile qnx_kit_run.c for the requested QNX architecture (cached by source hash)."""
    norm = normalize_arch(arch)
    src = runner_source_path()
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:12]
    out = state_root() / "runner" / norm / digest / "qnx_kit_run"
    if out.is_file():
        return out, digest

    env = resolve_sdp_env()
    qcc_bin = find_sdp_tool("qcc", env)
    if not qcc_bin:
        raise QakToolError("tool_missing", "qcc not found in QNX SDP PATH.")

    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".qnx_kit_run.{uuid.uuid4().hex[:8]}.tmp")
    variant = ARCH_MAP[norm][0]
    res = run_bounded(
        [qcc_bin, f"-V{variant}", "-O2", "-Wall", f'-DQAK_RUNNER_VER="{digest}"', "-o", str(tmp), str(src)],
        env=env,
        timeout_s=120.0,
    )
    if res.returncode != 0:
        raise QakToolError(
            "build_failed",
            "Failed to compile target-side runner helper qnx_kit_run.c.",
            details={"stderr": res.stderr.decode("utf-8", "replace")[-800:]},
        )
    os.replace(tmp, out)
    return out, digest


# ---------------------------------------------------------------------------
# Compiler Diagnostics Parser (GCC JSON + Text Fallback)
# ---------------------------------------------------------------------------

_GCC_TEXT_RE = re.compile(
    r"^(?P<file>[^:\n]+):(?P<line>\d+):(?:(?P<col>\d+):)?\s*(?P<sev>fatal error|error|warning|note):\s*(?P<msg>.+?)(?:\s+\[(?P<opt>-W[^\]]+)\])?$"
)


def parse_compiler_diagnostics(output: str) -> List[Dict[str, Any]]:
    """Extract structured diagnostics from GCC -fdiagnostics-format=json or text output."""
    diagnostics: List[Dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()

    for line in output.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("[{") or s.startswith("{\"kind\""):
            try:
                loaded = json.loads(s)
                items = loaded if isinstance(loaded, list) else [loaded]
                for item in items:
                    if not isinstance(item, dict) or "message" not in item:
                        continue
                    kind = str(item.get("kind", "error")).lower()
                    sev = "error" if "error" in kind else ("warning" if "warn" in kind else "note")
                    locs = item.get("locations") or []
                    caret = (locs[0].get("caret") if locs and isinstance(locs[0], dict) else {}) or {}
                    diag = {
                        "file": caret.get("file"),
                        "line": caret.get("line"),
                        "column": caret.get("column"),
                        "severity": sev,
                        "message": item.get("message", ""),
                        "option": item.get("option"),
                        "source": "gcc-json",
                    }
                    key = (diag["file"], diag["line"], diag["column"], diag["severity"], diag["message"])
                    if key not in seen:
                        seen.add(key)
                        diagnostics.append(diag)
                continue
            except json.JSONDecodeError:
                pass

        m = _GCC_TEXT_RE.match(s)
        if m:
            sev_raw = m.group("sev").lower()
            sev = "error" if "error" in sev_raw else ("warning" if sev_raw == "warning" else "note")
            diag = {
                "file": m.group("file"),
                "line": int(m.group("line")),
                "column": int(m.group("col")) if m.group("col") else None,
                "severity": sev,
                "message": m.group("msg"),
                "option": m.group("opt"),
                "source": "gcc-text",
            }
            key = (diag["file"], diag["line"], diag["column"], diag["severity"], diag["message"])
            if key not in seen:
                seen.add(key)
                diagnostics.append(diag)

    return diagnostics
