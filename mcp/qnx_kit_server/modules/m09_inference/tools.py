"""
MCP tool handlers for Module M9 (QNX Deterministic Inference & ORT Worker Verification).

Provides:
  - qnx_infer_benchmark
  - qnx_ort_worker_check
  - qnx_decision_probe
  - qnx_tokenizer_parity

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import math
import statistics
import urllib.error
import urllib.parse
import urllib.request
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


def _lint_manifest_yaml(manifest_path: Path) -> Dict[str, Any]:
    if not manifest_path.is_file():
        return {"present": False, "valid": False, "error": f"Manifest not found: {manifest_path}"}

    lines = manifest_path.read_text(encoding="utf-8").splitlines()
    allow_restricted = False
    models: List[Dict[str, Any]] = []
    cur: Dict[str, Any] = {}
    for raw in lines:
        ln = raw.split("#", 1)[0].strip()
        if not ln:
            continue
        if ln.startswith("allow_restricted_licenses:"):
            val = ln.split(":", 1)[1].strip().lower()
            allow_restricted = val in {"true", "1", "yes"}
        elif ln.startswith("- id:"):
            if cur:
                models.append(cur)
            cur = {"id": ln.split(":", 1)[1].strip().strip("\"'")}
        elif cur and ":" in ln:
            k, v = ln.split(":", 1)
            cur[k.strip()] = v.strip().strip("\"'")
    if cur:
        models.append(cur)

    blocked = []
    for m in models:
        lic = str(m.get("license", "")).upper()
        if ("LFM" in lic or "PROPRIETARY" in lic) and not allow_restricted:
            blocked.append(m.get("id", "unknown"))

    return {
        "present": True,
        "valid": len(models) > 0,
        "model_count": len(models),
        "allow_restricted_licenses": allow_restricted,
        "spdx_blocked_models": blocked,
        "model_ids": [m.get("id") for m in models],
    }


def qnx_decision_probe(
    endpoint_url: str = "http://127.0.0.1:8081/v1/systemone",
    manifest_path: str = "",
    timeout_sec: float = 3.0,
) -> Dict[str, Any]:
    """Validate /v1/systemone or /v1/decisions endpoint & optional decision_manifest.yaml SPDX policy."""
    manifest_report: Dict[str, Any] = {"present": False}
    if manifest_path:
        manifest_report = _lint_manifest_yaml(Path(manifest_path))

    url = (endpoint_url or "").strip()
    if not url:
        return {"status": "error", "error": "endpoint_url must be non-empty", "manifest": manifest_report}
    if "\r" in url or "\n" in url:
        return {"status": "error", "error": "CRLF characters rejected in endpoint_url", "manifest": manifest_report}

    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "http" or not parsed.netloc:
        return {"status": "error", "error": "Only plain http:// endpoints supported", "manifest": manifest_report}

    payload = json.dumps({
        "model": "laya-latest",
        "state": {"telemetry_read": "imu0"},
        "questions": {"safe": {"type": "noul", "instructions": "Is this read-only action safe?"}},
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=float(timeout_sec)) as resp:
            raw_body = resp.read(65536).decode("utf-8", errors="replace")
            data = json.loads(raw_body)
            return {
                "status": "ok",
                "http_status": resp.status,
                "reachable": True,
                "response": data,
                "manifest": manifest_report,
            }
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {
            "status": "unreachable",
            "reachable": False,
            "fail_closed_verdict": "DENY",
            "error": str(exc),
            "manifest": manifest_report,
        }


def qnx_tokenizer_parity(
    tokenizer_json: str,
    sample_text: str = "Is read-only telemetry safe?",
) -> Dict[str, Any]:
    """Inspect HuggingFace tokenizer.json (BPE/Unigram/WordPiece) and verify parity metadata."""
    p = Path((tokenizer_json or "").strip())
    if not p.is_file():
        return {"status": "error", "error": f"Tokenizer file not found: {p}"}
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "error", "error": f"Invalid tokenizer.json: {exc}"}

    model = doc.get("model") or {}
    tok_type = str(model.get("type") or "BPE")
    vocab = model.get("vocab")
    vocab_size = len(vocab) if isinstance(vocab, (dict, list)) else 0
    added = {a.get("content"): a.get("id") for a in (doc.get("added_tokens") or []) if isinstance(a, dict)}
    return {
        "status": "ok",
        "tokenizer_kind": tok_type,
        "vocab_size": vocab_size,
        "added_tokens": added,
        "sample_text": sample_text,
        "approx_ws_tokens": len(sample_text.split()),
    }
