"""
Runtime safety, cancellation, bounded subprocess, ELF inspection, and workspace
confinement primitives for `qnx-kit` MCP server.

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import signal
import struct
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence


class QakToolError(Exception):
    """Structured error raised inside MCP tool handlers."""

    def __init__(
        self,
        code: str,
        message: str,
        hint: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        err: Dict[str, Any] = {"code": self.code, "message": self.message}
        if self.hint:
            err["hint"] = self.hint
        if self.details:
            err["details"] = self.details
        return {"ok": False, "status": "error", "error": err}


def error_response(
    code: str,
    message: str,
    hint: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Return canonical structured error envelope."""
    return QakToolError(code, message, hint=hint, details=details).to_dict()


# ---------------------------------------------------------------------------
# Cancellation Registry
# ---------------------------------------------------------------------------

_CALL_LOCK = threading.RLock()
_ACTIVE_CANCELS: Dict[str, threading.Event] = {}
_ACTIVE_PROCS: Dict[str, List[subprocess.Popen[Any]]] = {}
_THREAD_CALL_ID = threading.local()


def current_call_id() -> Optional[str]:
    return getattr(_THREAD_CALL_ID, "call_id", None)


@contextlib.contextmanager
def bind_call_context(req_id: Any):
    """Associate the executing thread with a JSON-RPC request ID for cancellation."""
    key = str(req_id) if req_id is not None else None
    ev = threading.Event()
    if key is not None:
        with _CALL_LOCK:
            _ACTIVE_CANCELS[key] = ev
            _ACTIVE_PROCS.setdefault(key, [])
    prev = getattr(_THREAD_CALL_ID, "call_id", None)
    _THREAD_CALL_ID.call_id = key
    try:
        yield ev
    finally:
        _THREAD_CALL_ID.call_id = prev
        if key is not None:
            with _CALL_LOCK:
                _ACTIVE_CANCELS.pop(key, None)
                procs = _ACTIVE_PROCS.pop(key, [])
            for p in procs:
                _terminate_popen(p)


def cancel_request(req_id: Any) -> bool:
    """Signal cancellation for an in-flight tool call and kill its child processes."""
    key = str(req_id)
    with _CALL_LOCK:
        ev = _ACTIVE_CANCELS.get(key)
        procs = list(_ACTIVE_PROCS.get(key, []))
    if ev is not None:
        ev.set()
    for p in procs:
        _terminate_popen(p)
    return ev is not None or bool(procs)


def is_cancelled() -> bool:
    key = current_call_id()
    if key is None:
        return False
    with _CALL_LOCK:
        ev = _ACTIVE_CANCELS.get(key)
    return bool(ev and ev.is_set())


def _register_proc(proc: subprocess.Popen[Any]) -> Optional[str]:
    key = current_call_id()
    if key is None:
        return None
    with _CALL_LOCK:
        ev = _ACTIVE_CANCELS.get(key)
        if ev and ev.is_set():
            _terminate_popen(proc)
            raise QakToolError("cancelled", "Request was cancelled before subprocess launch.")
        _ACTIVE_PROCS.setdefault(key, []).append(proc)
    return key


def _unregister_proc(key: Optional[str], proc: subprocess.Popen[Any]) -> None:
    if key is None:
        return
    with _CALL_LOCK:
        bucket = _ACTIVE_PROCS.get(key)
        if bucket and proc in bucket:
            bucket.remove(proc)


def _terminate_popen(proc: subprocess.Popen[Any]) -> None:
    if proc.poll() is not None:
        return
    try:
        if os.name != "nt":
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
    except OSError:
        pass
    deadline = time.monotonic() + 0.5
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return
        time.sleep(0.05)
    try:
        if os.name != "nt":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Bounded Subprocess Execution
# ---------------------------------------------------------------------------

@dataclass
class BoundedRunResult:
    returncode: Optional[int]
    stdout: bytes
    stderr: bytes
    timed_out: bool
    cancelled: bool
    stdout_truncated: bool
    stderr_truncated: bool
    duration_s: float


def _drain_stream(
    stream: Any,
    limit: int,
    chunks: List[bytes],
    flag: List[bool],
) -> None:
    total = 0
    try:
        while True:
            buf = stream.read(65536)
            if not buf:
                break
            if total < limit:
                take = min(len(buf), limit - total)
                chunks.append(buf[:take])
                total += take
                if take < len(buf):
                    flag[0] = True
            else:
                flag[0] = True
    except (OSError, ValueError):
        pass
    finally:
        with contextlib.suppress(OSError):
            stream.close()


def run_bounded(
    argv: Sequence[str],
    *,
    cwd: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    stdin_bytes: Optional[bytes] = None,
    timeout_s: float = 60.0,
    max_output_bytes: int = 8 << 20,
) -> BoundedRunResult:
    """Execute a subprocess with hard wall-clock deadline, output caps, and cancel support."""
    t0 = time.monotonic()
    popen_kwargs: Dict[str, Any] = {
        "cwd": cwd,
        "env": env,
        "stdin": subprocess.PIPE if stdin_bytes is not None else subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True
    else:
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

    proc = subprocess.Popen(list(argv), **popen_kwargs)
    call_key = _register_proc(proc)
    out_chunks: List[bytes] = []
    err_chunks: List[bytes] = []
    out_trunc = [False]
    err_trunc = [False]

    t_out = threading.Thread(target=_drain_stream, args=(proc.stdout, max_output_bytes, out_chunks, out_trunc), daemon=True)
    t_err = threading.Thread(target=_drain_stream, args=(proc.stderr, max_output_bytes, err_chunks, err_trunc), daemon=True)
    t_out.start()
    t_err.start()

    if stdin_bytes is not None and proc.stdin is not None:
        try:
            proc.stdin.write(stdin_bytes)
            proc.stdin.flush()
        except OSError:
            pass
        finally:
            with contextlib.suppress(OSError):
                proc.stdin.close()

    timed_out = False
    cancelled = False
    deadline = t0 + max(0.1, float(timeout_s))
    try:
        while proc.poll() is None:
            if is_cancelled():
                cancelled = True
                _terminate_popen(proc)
                break
            if time.monotonic() >= deadline:
                timed_out = True
                _terminate_popen(proc)
                break
            time.sleep(0.05)
    finally:
        _unregister_proc(call_key, proc)

    t_out.join(timeout=2.0)
    t_err.join(timeout=2.0)
    if not timed_out and is_cancelled():
        cancelled = True
    return BoundedRunResult(
        returncode=proc.returncode,
        stdout=b"".join(out_chunks),
        stderr=b"".join(err_chunks),
        timed_out=timed_out,
        cancelled=cancelled,
        stdout_truncated=out_trunc[0],
        stderr_truncated=err_trunc[0],
        duration_s=round(time.monotonic() - t0, 4),
    )


# ---------------------------------------------------------------------------
# Workspace & Path Confinement
# ---------------------------------------------------------------------------

def configured_workspaces() -> List[Path]:
    """Return configured host workspace roots from QAK_WORKSPACE or QNX_MCP_WORKSPACE."""
    raw = os.environ.get("QAK_WORKSPACE") or os.environ.get("QNX_MCP_WORKSPACE") or ""
    if not raw.strip():
        return []
    sep = ";" if (os.name == "nt" and ";" in raw) else ":"
    roots: List[Path] = []
    for part in raw.split(sep):
        cleaned = part.strip()
        if cleaned:
            roots.append(Path(os.path.realpath(cleaned)))
    return roots


def is_within_roots(candidate: Path, roots: Iterable[Path]) -> bool:
    real_cand = Path(os.path.realpath(candidate))
    for root in roots:
        real_root = Path(os.path.realpath(root))
        if real_cand == real_root or real_root in real_cand.parents:
            return True
    return False


def check_host_path(path_str: str, field: str = "path", *, must_exist: bool = False) -> Path:
    """Validate host path string and enforce QAK_WORKSPACE confinement when set."""
    if not isinstance(path_str, str) or not path_str.strip() or "\x00" in path_str:
        raise QakToolError("invalid_argument", f"Invalid {field}: path must be a non-empty string.")
    p = Path(path_str)
    real = Path(os.path.realpath(p))
    roots = configured_workspaces()
    if roots and not is_within_roots(real, roots):
        raise QakToolError(
            "path_not_allowed",
            f"{field} '{real}' is outside configured workspace roots.",
            hint="Pass a path inside QAK_WORKSPACE or update QAK_WORKSPACE.",
            details={"field": field, "resolved_path": str(real)},
        )
    if must_exist and not real.exists():
        raise QakToolError("file_not_found", f"{field} not found: {real}", details={"field": field})
    return real


_REMOTE_PATH_RE = re.compile(r"^/[A-Za-z0-9._+/-]{1,255}$")
_SAFE_REMOTE_SEG_RE = re.compile(r"^[A-Za-z0-9._+-]+$")


def check_remote_path(path_str: str, field: str = "remote_path") -> str:
    """Validate remote QNX POSIX path without '.', '..', '//', or shell metacharacters."""
    if not isinstance(path_str, str) or not _REMOTE_PATH_RE.fullmatch(path_str):
        raise QakToolError(
            "invalid_argument",
            f"Invalid {field}: must be an absolute QNX path using [A-Za-z0-9._+/-] only.",
            details={"field": field},
        )
    if "//" in path_str or (len(path_str) > 1 and path_str.endswith("/")):
        raise QakToolError("invalid_argument", f"Invalid {field}: trailing or repeated slashes not allowed.")
    parts = [seg for seg in path_str.split("/") if seg]
    if any(seg in (".", "..") or not _SAFE_REMOTE_SEG_RE.fullmatch(seg) for seg in parts):
        raise QakToolError("invalid_argument", f"Invalid {field}: '.' or '..' segments are forbidden.")
    return path_str


# ---------------------------------------------------------------------------
# Build Flag Allowlist (anti-command-injection)
# ---------------------------------------------------------------------------

_SAFE_CC_FLAG_RE = re.compile(
    r"^(?:"
    r"-O[0-3sgz]?|-Ofast|"
    r"-g[0-3]?|-ggdb[0-3]?|-gdwarf(?:-[2-5])?|"
    r"-std=(?:c|gnu|c\+\+|gnu\+\+)[0-9a-z]{2,4}|"
    r"-W(?:no-)?(?:error=)?[A-Za-z0-9][A-Za-z0-9+-]*|"
    r"-D[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.,+:/=-]*)?|"
    r"-U[A-Za-z_][A-Za-z0-9_]*|"
    r"-l[A-Za-z0-9_][A-Za-z0-9_.+-]*|"
    r"-I[A-Za-z0-9._+/-]+|-L[A-Za-z0-9._+/-]+|"
    r"-f(?:no-)?[A-Za-z0-9][A-Za-z0-9+-]*(?:=[A-Za-z0-9_.,+-]+)?|"
    r"-m[a-z0-9][a-z0-9.+-]*(?:=[A-Za-z0-9_.,+-]+)?|"
    r"-pthread|-static|-shared|-pie|-no-pie|-rdynamic|-pedantic|-pedantic-errors|-w|-ansi"
    r")$"
)
_BLOCKED_F_PREFIXES = ("-fplugin", "-fno-plugin", "-fdump", "-fuse-ld", "-fprofile-")
_SAFE_MAKE_ARG_RE = re.compile(
    r"^(?:-j[1-9][0-9]{0,2}|-k|--keep-going|-s|--silent|-n|--dry-run|-w|"
    r"(?:CFLAGS|CXXFLAGS|LDFLAGS|V|VERBOSE|DEBUG)=[A-Za-z0-9_.,+/-]+|"
    r"[A-Za-z0-9_][A-Za-z0-9_.-]*)$"
)


def check_build_args(
    *,
    cflags: Sequence[str] = (),
    ldflags: Sequence[str] = (),
    make_args: Sequence[str] = (),
) -> None:
    """Validate extra compiler/linker/make arguments against a strict allowlist."""
    for field_name, items in (("cflags", cflags), ("ldflags", ldflags)):
        for arg in items:
            if not isinstance(arg, str) or any(arg.startswith(p) for p in _BLOCKED_F_PREFIXES):
                raise QakToolError(
                    "invalid_argument",
                    f"Disallowed {field_name} flag: {arg!r}",
                    hint="Use standard -O/-g/-W/-D/-I/-L/-l flags only; plugins/specs/wrappers are blocked.",
                )
            if not _SAFE_CC_FLAG_RE.fullmatch(arg):
                raise QakToolError(
                    "invalid_argument",
                    f"Disallowed {field_name} flag: {arg!r}",
                    hint="Avoid shell metacharacters, -wrapper, -specs=, or -Wl, passthrough flags.",
                )
            if arg.startswith(("-I", "-L")) and len(arg) > 2:
                check_host_path(arg[2:], field=field_name)

    for arg in make_args:
        if not isinstance(arg, str) or not _SAFE_MAKE_ARG_RE.fullmatch(arg):
            raise QakToolError(
                "invalid_argument",
                f"Disallowed make_args entry: {arg!r}",
                hint="Only simple make targets, -jN, -k/-s/-n, and safe flag vars are permitted.",
            )


# ---------------------------------------------------------------------------
# Lightweight ELF / GNU Build-ID Inspector (pure Python stdlib)
# ---------------------------------------------------------------------------

_ELF_MACHINES = {
    62: "x86_64",
    183: "aarch64le",
    40: "arm",
    3: "x86",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_gnu_build_id(note_bytes: bytes) -> Optional[str]:
    """Extract hex GNU build ID from an ELF PT_NOTE / SHT_NOTE buffer."""
    off = 0
    total = len(note_bytes)
    while off + 12 <= total:
        namesz, descsz, ntype = struct.unpack_from("<III", note_bytes, off)
        off += 12
        name_end = off + ((namesz + 3) & ~3)
        desc_end = name_end + ((descsz + 3) & ~3)
        if desc_end > total:
            break
        name = note_bytes[off : off + namesz].rstrip(b"\x00")
        desc = note_bytes[name_end : name_end + descsz]
        if name == b"GNU" and ntype == 3 and desc:
            return desc.hex()
        off = desc_end
    return None


def inspect_elf(path: Path) -> Optional[Dict[str, Any]]:
    """Inspect a 64-bit little-endian ELF binary or core file using stdlib `struct`."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) < 64 or data[:4] != b"\x7fELF":
        return None
    ei_class = data[4]
    ei_data = data[5]
    if ei_class != 2 or ei_data != 1:
        return {"elf": True, "class": ei_class, "endian": "little" if ei_data == 1 else "big"}

    e_type, e_machine, _, _, e_phoff, e_shoff, _, _, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = (
        struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
    )
    etype_name = {1: "relocatable", 2: "executable", 3: "shared", 4: "core"}.get(e_type, f"type_{e_type}")
    arch_name = _ELF_MACHINES.get(e_machine, f"machine_{e_machine}")

    interpreter: Optional[str] = None
    build_id: Optional[str] = None
    for i in range(e_phnum):
        ph_off = e_phoff + i * e_phentsize
        if ph_off + 56 > len(data):
            break
        p_type, _, p_offset, _, _, p_filesz, _, _ = struct.unpack_from("<IIQQQQQQ", data, ph_off)
        if p_type == 3 and p_offset + p_filesz <= len(data):  # PT_INTERP
            interpreter = data[p_offset : p_offset + p_filesz].split(b"\x00", 1)[0].decode("ascii", "replace")
        elif p_type == 4 and p_offset + p_filesz <= len(data):  # PT_NOTE
            found = parse_gnu_build_id(data[p_offset : p_offset + p_filesz])
            if found:
                build_id = found

    debug_info = False
    if e_shoff and e_shnum and e_shoff + e_shnum * e_shentsize <= len(data) and e_shstrndx < e_shnum:
        shstr_hdr = e_shoff + e_shstrndx * e_shentsize
        _, _, _, _, shstr_off, shstr_sz = struct.unpack_from("<IIQQQQ", data, shstr_hdr)[:6]
        shstr = data[shstr_off : shstr_off + shstr_sz] if shstr_off + shstr_sz <= len(data) else b""
        for i in range(e_shnum):
            sh_off = e_shoff + i * e_shentsize
            sh_name_idx, sh_type, _, _, s_off, s_sz = struct.unpack_from("<IIQQQQ", data, sh_off)[:6]
            sec_name = shstr[sh_name_idx:].split(b"\x00", 1)[0].decode("ascii", "replace") if sh_name_idx < len(shstr) else ""
            if sec_name.startswith(".debug_"):
                debug_info = True
            if sec_name == ".note.gnu.build-id" and not build_id and s_off + s_sz <= len(data):
                build_id = parse_gnu_build_id(data[s_off : s_off + s_sz])

    return {
        "elf": True,
        "type": etype_name,
        "arch": arch_name,
        "interpreter": interpreter,
        "qnx_loader": bool(interpreter and "ldqnx" in interpreter),
        "debug_info": debug_info,
        "build_id": build_id,
        "size": len(data),
    }
