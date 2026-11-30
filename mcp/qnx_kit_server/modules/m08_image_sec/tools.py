"""
MCP tool handlers for Module M8 (QNX IFS Image & Security Policy Audit).

Provides:
  - qnx_ifs_audit
  - qnx_secpol_check

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

_IFS_DEBUG_BINS = ("qconn", "telnetd", "pdebug", "gdb", "rshd")
_PERMS_WORLD_RE = re.compile(r"\bperms\s*=\s*0?[0-7]*[2367]\b|\b0?777\b|\b0?666\b")
_SECPOL_WILDCARD_RE = re.compile(r"\ballow\s+\*\b|\bprocmgr_ability\b.*\bALL\b", re.IGNORECASE)


def qnx_ifs_audit(build_file_text: str) -> Dict[str, Any]:
    """Audit a QNX mkifs .build file for image security and determinism hygiene."""
    if not isinstance(build_file_text, str) or not build_file_text.strip():
        return {
            "status": "empty",
            "finding_count": 0,
            "error_count": 0,
            "warning_count": 0,
            "findings": [],
            "security_grade": "unknown",
        }

    findings: List[Dict[str, Any]] = []
    lines = build_file_text.splitlines()
    has_procnto = False
    has_script = False
    has_secpol = "secpol" in build_file_text.lower()

    for idx, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        low = line.lower()

        if "procnto" in low:
            has_procnto = True
        if "[+script]" in low:
            has_script = True

        for dbg in _IFS_DEBUG_BINS:
            if re.search(rf"\b{dbg}\b", low):
                findings.append(
                    {
                        "line": idx,
                        "rule_id": "IFS-001",
                        "severity": "warning",
                        "message": f"Debug/remote-shell binary '{dbg}' included in IFS; remove for production images.",
                    }
                )

        if _PERMS_WORLD_RE.search(line):
            findings.append(
                {
                    "line": idx,
                    "rule_id": "IFS-002",
                    "severity": "error",
                    "message": "Overly permissive file/directory permissions (world-writable 666/777) in IFS build.",
                }
            )

        if "+raw" in low:
            findings.append(
                {
                    "line": idx,
                    "rule_id": "IFS-003",
                    "severity": "warning",
                    "message": "Uncompressed/raw attribute (+raw) detected; verify memory/flash budget.",
                }
            )

        if "setuid" in low or "[uid=0" in low:
            findings.append(
                {
                    "line": idx,
                    "rule_id": "IFS-004",
                    "severity": "warning",
                    "message": "Root/setuid execution attribute detected; prefer least-privilege uid/gid + procmgr_ability.",
                }
            )

    if not has_procnto:
        findings.append(
            {
                "line": 1,
                "rule_id": "IFS-010",
                "severity": "error",
                "message": "No procnto kernel binary referenced in IFS build file.",
            }
        )
    if not has_script:
        findings.append(
            {
                "line": 1,
                "rule_id": "IFS-011",
                "severity": "warning",
                "message": "No [+script] startup section found in IFS build file.",
            }
        )
    if not has_secpol:
        findings.append(
            {
                "line": 1,
                "rule_id": "IFS-012",
                "severity": "info",
                "message": "No secpol policy reference found; consider enabling QNX Security Policies for privilege containment.",
            }
        )

    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    grade = "fail" if errors > 0 else ("warn" if warnings > 0 else "pass")

    return {
        "status": "ok",
        "finding_count": len(findings),
        "error_count": errors,
        "warning_count": warnings,
        "findings": findings,
        "security_grade": grade,
    }


def qnx_secpol_check(policy_text: str) -> Dict[str, Any]:
    """Audit a QNX secpol security policy configuration for least-privilege compliance."""
    if not isinstance(policy_text, str) or not policy_text.strip():
        return {
            "status": "empty",
            "rule_count": 0,
            "finding_count": 0,
            "findings": [],
            "policy_grade": "unknown",
        }

    findings: List[Dict[str, Any]] = []
    rule_count = 0
    has_type_decl = False

    for idx, raw in enumerate(policy_text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        low = line.lower()

        if low.startswith("type "):
            has_type_decl = True
        if low.startswith(("allow ", "procmgr_ability", "type ", "on_error")):
            rule_count += 1

        if _SECPOL_WILDCARD_RE.search(line):
            findings.append(
                {
                    "line": idx,
                    "rule_id": "SECPOL-001",
                    "severity": "error",
                    "message": "Wildcard allow or ALL procmgr_ability grant violates least privilege.",
                }
            )

        if "untrusted" in low and ("allow " in low or "root" in low):
            findings.append(
                {
                    "line": idx,
                    "rule_id": "SECPOL-002",
                    "severity": "warning",
                    "message": "Grant involving 'untrusted' type detected; verify strict channel/path scoping.",
                }
            )

        if "ability" in low and ("setuid" in low or "mem_phys" in low):
            findings.append(
                {
                    "line": idx,
                    "rule_id": "SECPOL-003",
                    "severity": "warning",
                    "message": "High-privilege ability (setuid/mem_phys) granted; confirm hardware isolation.",
                }
            )

    if not has_type_decl:
        findings.append(
            {
                "line": 1,
                "rule_id": "SECPOL-010",
                "severity": "warning",
                "message": "No explicit 'type <name>' security domain declarations found.",
            }
        )

    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    grade = "fail" if errors > 0 else ("warn" if warnings > 0 else "pass")

    return {
        "status": "ok",
        "rule_count": rule_count,
        "finding_count": len(findings),
        "error_count": errors,
        "warning_count": warnings,
        "findings": findings,
        "policy_grade": grade,
    }
