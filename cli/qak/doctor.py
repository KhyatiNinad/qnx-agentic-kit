"""Environment diagnostics and doctor check for QNX 8.0 toolchain."""

import os
import shutil
import subprocess
import sys
from typing import Dict, Any, List


def check_qnx_env() -> Dict[str, Any]:
    """Check required and recommended QNX SDP 8.0 environment variables."""
    vars_to_check = ["QNX_TARGET", "QNX_HOST", "QNX_CONFIGURATION"]
    found = {}
    missing = []
    for var in vars_to_check:
        val = os.environ.get(var)
        if val:
            found[var] = val
        else:
            missing.append(var)

    return {
        "status": "PASS" if not missing else "WARN",
        "found": found,
        "missing": missing,
        "hint": (
            "Source qnxsdp-env.sh (e.g. `source ~/qnx800/qnxsdp-env.sh`) before running build commands."
            if missing
            else "QNX environment variables configured."
        ),
    }


def check_binaries() -> Dict[str, Any]:
    """Check required build, simulation, and tracing binaries."""
    binaries = {
        "qcc": "QNX C/C++ Compiler (qcc)",
        "mkqnximage": "QNX Target Image Builder (mkqnximage)",
        "qemu-system-x86_64": "QEMU x86_64 Emulator",
        "ssh": "OpenSSH Client",
        "traceprinter": "QNX Trace Event Ingestion Utility (traceprinter)",
    }
    results = {}
    missing = []
    for binary, desc in binaries.items():
        path = shutil.which(binary)
        if path:
            results[binary] = {"available": True, "path": path, "description": desc}
        else:
            results[binary] = {"available": False, "path": None, "description": desc}
            missing.append(binary)

    return {
        "status": "PASS" if not missing else "WARN",
        "binaries": results,
        "missing": missing,
    }


def check_kvm() -> Dict[str, Any]:
    """Check hardware virtualization acceleration (/dev/kvm)."""
    kvm_path = "/dev/kvm"
    if os.path.exists(kvm_path):
        readable = os.access(kvm_path, os.R_OK | os.W_OK)
        return {
            "status": "PASS" if readable else "WARN",
            "kvm_available": True,
            "accessible": readable,
            "timing_grade_potential": "Grade A (Hardware Virtualized)" if readable else "Grade B",
            "hint": "KVM accessible for high-fidelity timing." if readable else "Ensure user belongs to kvm group.",
        }

    return {
        "status": "INFO",
        "kvm_available": False,
        "timing_grade_potential": "Grade C (Relative emulation timing only)",
        "hint": (
            "/dev/kvm not found on host. On WSL2, enable nested virtualization in .wslconfig "
            "or run with QEMU TCG emulation (relative timing only)."
        ),
    }


def run_doctor(brief: bool = False) -> Dict[str, Any]:
    """Run full doctor diagnostics."""
    qnx_env = check_qnx_env()
    bins = check_binaries()
    kvm = check_kvm()

    overall_pass = qnx_env["status"] == "PASS" and "qcc" not in bins["missing"]

    report = {
        "overall_status": "PASS" if overall_pass else "WARN",
        "qnx_env": qnx_env,
        "binaries": bins,
        "kvm": kvm,
    }

    if brief:
        return {
            "status": report["overall_status"],
            "sdp_loaded": qnx_env["status"] == "PASS",
            "qcc": not ("qcc" in bins["missing"]),
            "qemu": not ("qemu-system-x86_64" in bins["missing"]),
            "kvm": kvm["kvm_available"],
            "timing_grade": kvm["timing_grade_potential"],
        }

    return report


def main(argv: List[str] | None = None) -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="qak doctor: Verify QNX 8.0 agent environment.")
    parser.add_argument("--brief", action="store_true", help="Print single-line summary.")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON.")
    args = parser.parse_args(argv)

    report = run_doctor(brief=args.brief)
    passed = report.get("overall_status") == "PASS" or report.get("status") == "PASS"

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if passed else 1

    if args.brief:
        status = report["status"]
        sdp = "SDP: OK" if report["sdp_loaded"] else "SDP: Not Sourced"
        qcc = "qcc: OK" if report["qcc"] else "qcc: Missing"
        kvm = "KVM: Active" if report["kvm"] else "KVM: None (Grade C timing)"
        print(f"[qak doctor] {status} | {sdp} | {qcc} | {kvm}")
        return 0 if passed else 1

    print("========================================")
    print("      QNX Agentic Kit Environment       ")
    print("========================================")
    print(f"Overall Status: {report['overall_status']}\n")

    print("[1] Environment Variables:")
    for k, v in report["qnx_env"]["found"].items():
        print(f"  + {k}: {v}")
    for m in report["qnx_env"]["missing"]:
        print(f"  - {m}: Missing")
    print(f"  Hint: {report['qnx_env']['hint']}\n")

    print("[2] Required Binaries:")
    for b, info in report["binaries"]["binaries"].items():
        mark = "✓" if info["available"] else "✗"
        print(f"  [{mark}] {b:20} : {info['description']}")
    if report["binaries"]["missing"]:
        print(f"  Missing utilities: {', '.join(report['binaries']['missing'])}\n")
    else:
        print("  All primary binaries located.\n")

    print("[3] Virtualization & Timing Grade:")
    print(f"  KVM Device Present: {report['kvm']['kvm_available']}")
    print(f"  Timing Grade Potential: {report['kvm']['timing_grade_potential']}")
    print(f"  Note: {report['kvm']['hint']}\n")

    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
