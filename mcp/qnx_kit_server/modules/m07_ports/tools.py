"""
MCP tool handlers for Module M7 (QNX Porting Audit & Patch Verification).

Provides:
  - qnx_port_audit
  - qnx_port_patch_check

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

_LINUX_ONLY_HEADERS: Tuple[Tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r'#\s*include\s*[<"]sys/epoll\.h[>"]'), "PORT-001", "Linux epoll.h is unavailable on QNX 8.0; use ionotify() or select()/poll()."),
    (re.compile(r'#\s*include\s*[<"]sys/eventfd\.h[>"]'), "PORT-002", "Linux eventfd.h is unavailable on QNX 8.0; use QNX pulses (MsgSendPulse) or pipes."),
    (re.compile(r'#\s*include\s*[<"]sys/timerfd\.h[>"]'), "PORT-003", "Linux timerfd.h is unavailable on QNX 8.0; use timer_create() with SIGEV_PULSE."),
    (re.compile(r'#\s*include\s*[<"]linux/[^>"]+[>"]'), "PORT-004", "Linux kernel header detected; guard with #ifndef __QNXNTO__ or replace with POSIX/QNX API."),
    (re.compile(r'#\s*include\s*[<"]execinfo\.h[>"]'), "PORT-005", "glibc execinfo.h backtrace() is not standard on QNX; guard with #ifndef __QNXNTO__."),
    (re.compile(r'#\s*include\s*[<"]sys/signalfd\.h[>"]'), "PORT-006", "Linux signalfd.h is unavailable on QNX 8.0; use sigwaitinfo() or SIGEV_PULSE."),
    (re.compile(r'#\s*include\s*[<"]sys/inotify\.h[>"]'), "PORT-007", "Linux inotify.h is unavailable on QNX 8.0; use ionotify() or polling."),
    (re.compile(r'#\s*include\s*[<"]sys/prctl\.h[>"]'), "PORT-008", "Linux prctl.h is unavailable on QNX 8.0; use pthread_setname_np() or procmgr APIs."),
    (re.compile(r'#\s*include\s*[<"]sys/sendfile\.h[>"]'), "PORT-009", "Linux sendfile.h is unavailable on QNX 8.0; copy via read()/write() loop."),
    (re.compile(r'#\s*include\s*[<"]sys/sysinfo\.h[>"]'), "PORT-013", "Linux sys/sysinfo.h is unavailable on QNX 8.0; query _syspage_ptr or /proc."),
    (re.compile(r'#\s*include\s*[<"]gnu/libc-version\.h[>"]'), "PORT-014", "glibc gnu/libc-version.h is unavailable on QNX libc."),
    (re.compile(r'#\s*include\s*[<"]features\.h[>"]'), "PORT-015", "glibc features.h is non-portable; rely on <sys/platform.h> or POSIX feature macros."),
    (re.compile(r'#\s*include\s*[<"]byteswap\.h[>"]'), "PORT-016", "Linux byteswap.h is unavailable on QNX; use <gulliver.h> (ENDIAN_SWAP*) or compiler builtins."),
    (re.compile(r'#\s*include\s*[<"]endian\.h[>"]'), "PORT-017", "Linux endian.h may differ; on QNX check <sys/param.h> or <gulliver.h>."),
)

_GLIBC_ISMS: Tuple[Tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"\bmalloc_trim\s*\("), "PORT-010", "glibc malloc_trim() is unavailable on QNX; remove or guard with #ifndef __QNXNTO__."),
    (re.compile(r"\bpthread_yield\s*\("), "PORT-011", "pthread_yield() is deprecated/Linux-specific; use sched_yield()."),
    (re.compile(r"\bstrdupa\s*\("), "PORT-012", "glibc strdupa() is non-portable; use strdup() with explicit free or stack buffer."),
    (re.compile(r"\bstrndupa\s*\("), "PORT-018", "glibc strndupa() is non-portable; use strndup() or bounded stack buffer."),
    (re.compile(r"\bsched_setaffinity\s*\("), "PORT-019", "Linux sched_setaffinity() is unavailable on QNX 8.0; use ThreadCtl(_NTO_TCTL_RUNMASK, ...)."),
    (re.compile(r"\bsched_getaffinity\s*\("), "PORT-022", "Linux sched_getaffinity() is unavailable on QNX 8.0; use ThreadCtl(_NTO_TCTL_RUNMASK_GET_AND_SET_INHERIT, ...)."),
    (re.compile(r"\bpthread_setaffinity_np\s*\("), "PORT-023", "pthread_setaffinity_np() is unavailable on QNX 8.0; use ThreadCtl(_NTO_TCTL_RUNMASK, ...)."),
    (re.compile(r"\bmemfd_create\s*\("), "PORT-024", "Linux memfd_create() is unavailable on QNX 8.0; use shm_open() + shm_ctl()."),
    (re.compile(r"\bgettid\s*\("), "PORT-025", "Linux gettid() syscall wrapper is unavailable on QNX; use pthread_self() or gettid via Neutrino."),
    (re.compile(r"\bsyscall\s*\(\s*SYS_"), "PORT-026", "Linux raw syscall(SYS_*) is invalid on QNX Neutrino microkernel."),
    (re.compile(r"\bprctl\s*\("), "PORT-027", "Linux prctl() is unavailable on QNX; guard with #ifndef __QNXNTO__."),
    (re.compile(r"\bmallopt\s*\("), "PORT-028", "glibc mallopt() extensions differ on QNX allocator; guard or review."),
    (re.compile(r"\bdlvsym\s*\("), "PORT-029", "GNU dlvsym() is unavailable on QNX ldqnx; use standard dlsym()."),
    (re.compile(r"\bsecure_getenv\s*\("), "PORT-031", "GNU secure_getenv() is unavailable on QNX; check issetugid() + getenv()."),
    (re.compile(r"\brawmemchr\s*\("), "PORT-032", "GNU rawmemchr() is unavailable on QNX; use standard memchr() or strchr()."),
    (re.compile(r"\bSO_REUSEPORT\b"), "PORT-033", "Verify SO_REUSEPORT support under QNX 8.0 io-sock; guard with #ifdef SO_REUSEPORT."),
    (re.compile(r"\b(?:SCHED_APS_|SchedCtl\s*\(\s*SCHED_APS)"), "PORT-034", "Adaptive Partitioning Scheduler (APS) was removed in QNX OS 8.0; use priority/runmask scheduling."),
    (re.compile(r"\bio-pkt\b"), "PORT-035", "io-pkt was replaced by io-sock in QNX OS 8.0; update network configuration."),
    (re.compile(r"\bepoll_(?:create1?|ctl|wait)\s*\("), "PORT-036", "Linux epoll API is unavailable on QNX 8.0; port to ionotify() or select()/poll()."),
)

_RT_ALLOC_RE = re.compile(r"\b(malloc|calloc|realloc|new\s+[A-Za-z_])\b")
_QNX_GUARD_RE = re.compile(r"__QNXNTO__")
_SOCKET_API_RE = re.compile(r"\b(socket|bind|listen|accept|connect|setsockopt)\s*\(")
_SOURCE_EXTS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".cmake"}


def _audit_text(text: str, filename: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    has_qnx_guard = bool(_QNX_GUARD_RE.search(text))
    lines = text.splitlines()
    guard_stack: List[str] = []
    is_cmake = filename.endswith("CMakeLists.txt") or filename.endswith(".cmake")

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if re.match(r"^#\s*if(?:n?def)?\b", stripped):
            if "__QNXNTO__" in stripped:
                guard_stack.append("qnx_if")
            else:
                guard_stack.append("other")
        elif re.match(r"^#\s*elif\b", stripped) and guard_stack:
            guard_stack[-1] = "qnx_if" if "__QNXNTO__" in stripped else "other"
        elif re.match(r"^#\s*else\b", stripped) and guard_stack:
            if guard_stack[-1] == "qnx_if":
                guard_stack[-1] = "qnx_else"
        elif re.match(r"^#\s*endif\b", stripped) and guard_stack:
            guard_stack.pop()

        in_qnx_guard = any(g in ("qnx_if", "qnx_else") for g in guard_stack)

        if not is_cmake and not in_qnx_guard:
            for pat, code, msg in _LINUX_ONLY_HEADERS + _GLIBC_ISMS:
                if pat.search(line):
                    findings.append(
                        {
                            "file": filename,
                            "line": idx,
                            "rule_id": code,
                            "severity": "error",
                            "message": msg,
                        }
                    )

        if is_cmake:
            if _SOCKET_API_RE.search(line) and "socket" not in text:
                findings.append(
                    {
                        "file": filename,
                        "line": idx,
                        "rule_id": "PORT-020",
                        "severity": "warning",
                        "message": "Check socket linkage on QNX (link against `socket` library under QNX).",
                    }
                )

    if not has_qnx_guard and _SOCKET_API_RE.search(text) and filename.endswith((".c", ".cpp", ".cc")):
        findings.append(
            {
                "file": filename,
                "line": 1,
                "rule_id": "PORT-021",
                "severity": "info",
                "message": "Consider adding #ifdef __QNXNTO__ platform guards for QNX-specific socket/channel paths.",
            }
        )

    if filename.endswith((".cpp", ".cc", ".c")) and _RT_ALLOC_RE.search(text) and "arena" not in text.lower():
        findings.append(
            {
                "file": filename,
                "line": 1,
                "rule_id": "PORT-030",
                "severity": "warning",
                "message": "Dynamic heap allocation detected without pre-allocated ArenaAllocator; avoid heap alloc in RT hot paths.",
            }
        )

    return findings


def qnx_port_audit(source_path_or_text: str, project_name: str = "port") -> Dict[str, Any]:
    """Audit C/C++/CMake source file, directory, or raw snippet for QNX 8.0 portability."""
    if not isinstance(source_path_or_text, str) or not source_path_or_text.strip():
        return {
            "status": "empty",
            "project_name": project_name,
            "files_scanned": 0,
            "finding_count": 0,
            "findings": [],
            "readiness_grade": "unknown",
        }

    candidate = Path(source_path_or_text)
    findings: List[Dict[str, Any]] = []
    files_scanned = 0

    if candidate.exists():
        if candidate.is_file():
            files = [candidate]
        else:
            files = [
                p
                for p in sorted(candidate.rglob("*"))
                if p.is_file() and (p.suffix.lower() in _SOURCE_EXTS or p.name == "CMakeLists.txt")
            ]
        for fpath in files:
            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            files_scanned += 1
            findings.extend(_audit_text(content, str(fpath)))
    else:
        files_scanned = 1
        findings.extend(_audit_text(source_path_or_text, "<inline>"))

    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    if errors > 0:
        grade = "blocked"
    elif warnings > 0:
        grade = "needs_review"
    else:
        grade = "ready"

    return {
        "status": "ok",
        "project_name": project_name,
        "files_scanned": files_scanned,
        "finding_count": len(findings),
        "error_count": errors,
        "warning_count": warnings,
        "findings": findings,
        "readiness_grade": grade,
        "summary": f"Scanned {files_scanned} file(s): {errors} error(s), {warnings} warning(s). Readiness: {grade}.",
    }


def qnx_port_patch_check(diff_text: str, allow_unsafe: bool = False) -> Dict[str, Any]:
    """Verify a unified diff patch for QNX 8.0 porting hygiene and safety."""
    if not isinstance(diff_text, str) or not diff_text.strip():
        return {
            "status": "empty",
            "files_touched": [],
            "additions": 0,
            "deletions": 0,
            "issues": ["Empty diff provided."],
            "approved": False,
        }

    files_touched: List[str] = []
    additions = 0
    deletions = 0
    issues: List[Dict[str, Any]] = []
    current_file = "<unknown>"

    for lineno, raw in enumerate(diff_text.splitlines(), start=1):
        if raw.startswith("+++ "):
            fname = raw[4:].strip()
            if fname.startswith("b/"):
                fname = fname[2:]
            current_file = fname
            if fname not in files_touched and fname != "/dev/null":
                files_touched.append(fname)
            continue
        if raw.startswith("--- ") or raw.startswith("@@"):
            continue
        if raw.startswith("+"):
            additions += 1
            added = raw[1:]
            for pat, code, msg in _LINUX_ONLY_HEADERS + _GLIBC_ISMS:
                if pat.search(added):
                    issues.append({"file": current_file, "diff_line": lineno, "rule_id": code, "severity": "error", "message": msg})
            if re.search(r"\b(system|popen)\s*\(", added):
                issues.append(
                    {
                        "file": current_file,
                        "diff_line": lineno,
                        "rule_id": "PATCH-001",
                        "severity": "error",
                        "message": "Unsafe shell execution (system/popen) introduced in patch.",
                    }
                )
            if re.search(r"(/usr/bin/|/lib64/)", added):
                issues.append(
                    {
                        "file": current_file,
                        "diff_line": lineno,
                        "rule_id": "PATCH-002",
                        "severity": "warning",
                        "message": "Hardcoded Linux host path (/usr/bin or /lib64) detected.",
                    }
                )
        elif raw.startswith("-"):
            deletions += 1

    has_errors = any(i["severity"] == "error" for i in issues)
    approved = (not has_errors) or bool(allow_unsafe)

    return {
        "status": "ok",
        "files_touched": files_touched,
        "additions": additions,
        "deletions": deletions,
        "issue_count": len(issues),
        "issues": issues,
        "approved": approved,
        "summary": f"Patch touches {len(files_touched)} file(s) (+{additions}/-{deletions}) with {len(issues)} issue(s). Approved={approved}.",
    }
