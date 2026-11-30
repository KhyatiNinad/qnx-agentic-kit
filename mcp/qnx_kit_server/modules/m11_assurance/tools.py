"""
MCP tool handlers for Module M11 (QNX Assurance Case & CI Gate Evaluation).

Provides:
  - qnx_assurance_case
  - qnx_ci_gate_eval

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

_GRADE_C_CAVEAT = "QEMU timing is relative only — not hardware-grade"

_DEFAULT_POLICY: Dict[str, Any] = {
    "max_critical_lint": 0,
    "min_pass_rate": 1.0,
    "require_rta_schedulable": True,
    "min_evidence_completeness": 0.8,
    "require_hardware_grade_for_release": True,
    "release_mode": False,
}


def qnx_assurance_case(
    system_name: str,
    evidence: Optional[Dict[str, Any]] = None,
    claims: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Assemble and score a structured GSN-style assurance case for a QNX target."""
    ev = evidence or {}
    name = (system_name or "qnx-system").strip()

    default_claims = [
        {
            "id": "G1",
            "goal": "Real-time code adheres to QNX 8.0 deterministic coding rules",
            "evidence_key": "lint_clean",
            "required": True,
        },
        {
            "id": "G2",
            "goal": "Task set is schedulable under fixed-priority RTA",
            "evidence_key": "rta_schedulable",
            "required": True,
        },
        {
            "id": "G3",
            "goal": "Functional and regression tests pass",
            "evidence_key": "tests_passed",
            "required": True,
        },
        {
            "id": "G4",
            "goal": "Timing evidence is collected and graded",
            "evidence_key": "timing_grade",
            "required": True,
        },
        {
            "id": "G5",
            "goal": "Porting/cross-compile hygiene verified",
            "evidence_key": "port_audit_clean",
            "required": False,
        },
    ]

    claim_defs = claims if claims else default_claims
    evaluated_claims: List[Dict[str, Any]] = []
    gaps: List[str] = []
    supported_count = 0

    for c in claim_defs:
        cid = str(c.get("id", "G?"))
        goal = str(c.get("goal", ""))
        key = str(c.get("evidence_key", ""))
        required = bool(c.get("required", True))
        val = ev.get(key)

        if key == "timing_grade":
            grade = str(val).upper() if val else ""
            if grade in {"A", "B", "C"}:
                status = "supported" if grade in {"A", "B"} else "partial"
                supported_count += 1 if grade in {"A", "B"} else 0.5
                if grade == "C":
                    gaps.append(f"{cid}: Timing evidence is Grade C ({_GRADE_C_CAVEAT}).")
            else:
                status = "unsupported"
                gaps.append(f"{cid}: Missing timing_grade evidence (A/B/C).")
        elif bool(val):
            status = "supported"
            supported_count += 1
        else:
            status = "unsupported"
            if required:
                gaps.append(f"{cid}: Missing required evidence '{key}' ({goal}).")

        evaluated_claims.append(
            {
                "id": cid,
                "goal": goal,
                "evidence_key": key,
                "required": required,
                "status": status,
                "observed": val,
            }
        )

    total = max(1, len(evaluated_claims))
    completeness = round(supported_count / total, 4)
    timing_grade = str(ev.get("timing_grade", "C")).upper()
    timing_caveat = _GRADE_C_CAVEAT if timing_grade == "C" else None

    required_unsupported = any(
        c["required"] and c["status"] == "unsupported" for c in evaluated_claims
    )
    if required_unsupported:
        verdict = "incomplete"
    elif completeness >= 1.0:
        verdict = "complete"
    else:
        verdict = "provisional"

    return {
        "status": "ok",
        "system_name": name,
        "overall_verdict": verdict,
        "completeness_score": completeness,
        "claims": evaluated_claims,
        "gaps": gaps,
        "timing_grade": timing_grade if timing_grade in {"A", "B", "C"} else None,
        "timing_caveat": timing_caveat,
    }


def qnx_ci_gate_eval(
    metrics: Dict[str, Any],
    policy: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Evaluate deterministic CI/Tollgate pass/fail criteria."""
    pol = {**_DEFAULT_POLICY, **(policy or {})}
    m = metrics or {}

    checks: List[Dict[str, Any]] = []
    blocking_failures: List[str] = []
    warnings: List[str] = []

    if "critical_lint_findings" not in m or m["critical_lint_findings"] is None:
        critical_lint = None
        lint_ok = False
        blocking_failures.append("Missing required metric 'critical_lint_findings' (fail-closed).")
    else:
        critical_lint = int(m["critical_lint_findings"])
        lint_ok = critical_lint <= int(pol["max_critical_lint"])
        if not lint_ok:
            blocking_failures.append(f"Critical lint findings ({critical_lint}) exceed max ({pol['max_critical_lint']}).")
    checks.append({"gate": "lint_clean", "passed": lint_ok, "observed": critical_lint, "threshold": pol["max_critical_lint"]})

    if "pass_rate" not in m or m["pass_rate"] is None:
        pass_rate = None
        pass_ok = False
        blocking_failures.append("Missing required metric 'pass_rate' (fail-closed).")
    else:
        pass_rate = float(m["pass_rate"])
        pass_ok = pass_rate >= float(pol["min_pass_rate"])
        if not pass_ok:
            blocking_failures.append(f"Test pass_rate ({pass_rate:.2f}) below min ({pol['min_pass_rate']:.2f}).")
    checks.append({"gate": "pass_rate", "passed": pass_ok, "observed": pass_rate, "threshold": pol["min_pass_rate"]})

    if pol["require_rta_schedulable"]:
        rta_ok = bool(m.get("rta_schedulable") is True)
        checks.append({"gate": "rta_schedulable", "passed": rta_ok, "observed": m.get("rta_schedulable"), "threshold": True})
        if not rta_ok:
            blocking_failures.append("RTA schedulability check did not pass (or metric missing).")

    if "evidence_completeness" not in m or m["evidence_completeness"] is None:
        ev_comp = None
        ev_ok = False
        blocking_failures.append("Missing required metric 'evidence_completeness' (fail-closed).")
    else:
        ev_comp = float(m["evidence_completeness"])
        ev_ok = ev_comp >= float(pol["min_evidence_completeness"])
        if not ev_ok:
            blocking_failures.append(
                f"Evidence completeness ({ev_comp:.2f}) below min ({pol['min_evidence_completeness']:.2f})."
            )
    checks.append({"gate": "evidence_completeness", "passed": ev_ok, "observed": ev_comp, "threshold": pol["min_evidence_completeness"]})

    timing_grade = str(m.get("timing_grade", "C")).upper()
    release_mode = bool(pol.get("release_mode", False))
    grade_ok = True
    if timing_grade == "C":
        warnings.append(_GRADE_C_CAVEAT)
        if release_mode and pol.get("require_hardware_grade_for_release", True):
            grade_ok = False
            blocking_failures.append("Release gate requires Grade A or B timing evidence (observed Grade C).")
    checks.append({"gate": "timing_grade", "passed": grade_ok, "observed": timing_grade, "release_mode": release_mode})

    gate_passed = len(blocking_failures) == 0
    release_ready = gate_passed and timing_grade in {"A", "B"}

    return {
        "status": "ok",
        "gate_passed": gate_passed,
        "release_ready": release_ready,
        "checks": checks,
        "blocking_failures": blocking_failures,
        "warnings": warnings,
    }
