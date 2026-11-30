"""
Timing grade classification and caveat attachment for Module M5 (RT Evidence).

Grades:
  - Grade A: Hardware target (bare-metal / real QNX hardware target)
  - Grade B: KVM-accelerated virtualization
  - Grade C: QEMU TCG / host simulator / synthetic trace

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

GRADE_C_CAVEAT = "QEMU timing is relative only — not hardware-grade"

TIMING_GRADES: Dict[str, Dict[str, Any]] = {
    "A": {
        "grade": "A",
        "label": "Hardware-grade",
        "description": "Captured on physical hardware target with deterministic clock source.",
        "timing_caveat": None,
    },
    "B": {
        "grade": "B",
        "label": "KVM-accelerated",
        "description": "Captured under KVM hardware virtualization; near-native CPU, paravirt timer caveats apply.",
        "timing_caveat": "KVM timing reflects virtualized timer/interrupt delivery; validate final WCET on hardware.",
    },
    "C": {
        "grade": "C",
        "label": "QEMU TCG / Host Sim",
        "description": "Captured under QEMU TCG emulation, host simulation, or synthetic fixture.",
        "timing_caveat": GRADE_C_CAVEAT,
    },
}

_HARDWARE_HINTS = ("hardware", "hw", "bare-metal", "baremetal", "board", "rpi", "imx", "jetson", "x86_hw", "grade_a")
_KVM_HINTS = ("kvm", "whpx", "hvf", "hyperv", "virt", "grade_b")
_QEMU_HINTS = ("qemu", "tcg", "sim", "simulator", "host", "synthetic", "mock", "grade_c")


def _tokenize_target(target: str) -> set[str]:
    import re
    tokens = {tok for tok in re.split(r"[^a-z0-9]+", target.lower()) if tok}
    # Preserve hyphenated literals like bare-metal / x86_hw / grade_a
    for part in target.lower().split():
        tokens.add(part)
    return tokens


def classify_timing_grade(
    target: Optional[str] = None,
    grade: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Classify the timing evidence grade (A, B, or C) and return grade metadata.

    Always attaches ``timing_caveat: "QEMU timing is relative only — not hardware-grade"``
    for Grade C.
    """
    resolved = "C"

    if grade:
        g = grade.strip().upper()
        if g in TIMING_GRADES:
            resolved = g

    if not grade and metadata:
        meta_grade = metadata.get("timing_grade") or metadata.get("grade")
        if isinstance(meta_grade, str) and meta_grade.strip().upper() in TIMING_GRADES:
            resolved = meta_grade.strip().upper()
        elif isinstance(metadata.get("target"), str) and not target:
            target = metadata["target"]

    if not grade and target:
        t = target.strip().lower()
        tokens = _tokenize_target(t)
        # Check downgrade tokens first so "qemu_aarch64_virt" or "qnx_board_sim" -> Grade C, not B/A.
        if t in ("c", "grade_c", "grade-c") or any(h in tokens for h in _QEMU_HINTS):
            resolved = "C"
        elif t in ("b", "grade_b", "grade-b") or any(h in tokens for h in _KVM_HINTS):
            resolved = "B"
        elif t in ("a", "grade_a", "grade-a") or any(h in tokens for h in _HARDWARE_HINTS):
            resolved = "A"

    info = dict(TIMING_GRADES[resolved])
    if resolved == "C":
        info["timing_caveat"] = GRADE_C_CAVEAT
    return info


def attach_timing_grade(
    payload: Dict[str, Any],
    target: Optional[str] = None,
    grade: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Attach ``timing_grade``, ``timing_grade_label``, and ``timing_caveat`` to a result dict."""
    info = classify_timing_grade(target=target, grade=grade, metadata=metadata)
    payload["timing_grade"] = info["grade"]
    payload["timing_grade_label"] = info["label"]
    if info["timing_caveat"] is not None:
        payload["timing_caveat"] = info["timing_caveat"]
    else:
        payload.setdefault("timing_caveat", None)
    return payload
