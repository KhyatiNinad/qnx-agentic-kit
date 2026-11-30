"""
MCP tool handlers for Module M9 (QNX Deterministic Inference & ORT Worker Verification).

Provides:
  - qnx_infer_benchmark
  - qnx_ort_worker_check

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import math
import statistics
from pathlib import Path
from typing import Any, Dict, List


def _percentile(sorted_vals: List[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    if lo == hi:
        return sorted_vals[lo]
    frac = rank - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def qnx_infer_benchmark(
    samples_us: List[float],
    budget_us: float = 5000.0,
) -> Dict[str, Any]:
    """Summarize inference latency samples (us) and evaluate real-time budget compliance."""
    if not samples_us:
        return {
            "status": "empty",
            "count": 0,
            "within_budget": False,
        }

    try:
        vals = sorted(float(x) for x in samples_us)
    except (TypeError, ValueError) as exc:
        return {
            "status": "error",
            "error": f"Invalid sample values: {exc}",
        }

    mean_us = statistics.mean(vals)
    std_us = statistics.pstdev(vals) if len(vals) > 1 else 0.0
    p50 = _percentile(vals, 50.0)
    p95 = _percentile(vals, 95.0)
    p99 = _percentile(vals, 99.0)
    exceedances = sum(1 for v in vals if v > budget_us)

    return {
        "status": "ok",
        "count": len(vals),
        "min_us": round(vals[0], 3),
        "max_us": round(vals[-1], 3),
        "mean_us": round(mean_us, 3),
        "p50_us": round(p50, 3),
        "p95_us": round(p95, 3),
        "p99_us": round(p99, 3),
        "std_us": round(std_us, 3),
        "budget_us": float(budget_us),
        "exceedance_count": exceedances,
        "within_budget": p99 <= float(budget_us),
    }


def qnx_ort_worker_check(model_path: str = "/tmp/risk_model.onnx") -> Dict[str, Any]:
    """Verify ONNX Runtime (ORT) C-worker model path, schema contract, and RT readiness."""
    raw_path = (model_path or "").strip()
    if not raw_path:
        return {
            "status": "error",
            "error": "model_path must be non-empty.",
            "rt_ready": False,
        }

    p = Path(raw_path)
    valid_ext = p.suffix.lower() == ".onnx"
    exists = p.is_file()
    size_bytes = p.stat().st_size if exists else 0

    warnings: List[str] = []
    if not valid_ext:
        warnings.append(f"Expected '.onnx' model extension, got '{p.suffix or '<none>'}'.")
    if not exists:
        warnings.append(f"Model file '{raw_path}' not found on host; worker will require deployment to target.")

    ort_rt_contract = {
        "execution_provider": "CPUExecutionProvider",
        "intra_op_num_threads": 1,
        "inter_op_num_threads": 1,
        "graph_optimization_level": "ORT_ENABLE_ALL",
        "memory_pattern": False,
        "arena_preallocated": True,
        "ipc_transport": "QNX_SHM_PULSE",
    }

    return {
        "status": "ok",
        "model_path": raw_path,
        "valid_extension": valid_ext,
        "exists_on_host": exists,
        "size_bytes": size_bytes,
        "ort_rt_contract": ort_rt_contract,
        "warnings": warnings,
        "rt_ready": bool(valid_ext and exists),
    }
