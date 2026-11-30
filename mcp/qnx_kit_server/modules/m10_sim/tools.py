"""
MCP tool handlers for Module M10 (QNX Simulation Bridge & Step-Lock Verification).

Provides:
  - qnx_sim_bridge_status
  - qnx_sim_step

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from typing import Any, Dict

_SIM_STATE: Dict[str, Any] = {
    "step_count": 0,
    "sim_time_ms": 0.0,
    "position": 0.0,
    "velocity": 0.0,
}


def qnx_sim_bridge_status() -> Dict[str, Any]:
    """Return status and capabilities of the QNX deterministic simulation bridge."""
    return {
        "status": "ok",
        "bridge_mode": "deterministic_step_lock",
        "transport": "offline_plant_model",
        "default_dt_ms": 10.0,
        "step_count": _SIM_STATE["step_count"],
        "sim_time_ms": round(_SIM_STATE["sim_time_ms"], 3),
        "state": {
            "position": round(_SIM_STATE["position"], 6),
            "velocity": round(_SIM_STATE["velocity"], 6),
        },
        "timing_grade": "C",
        "timing_caveat": "Simulation timing is relative only — not hardware-grade.",
    }


def qnx_sim_step(action: Any, dt_ms: float = 10.0) -> Dict[str, Any]:
    """Advance the deterministic simulation plant by one step of `dt_ms` milliseconds."""
    try:
        dt = float(dt_ms)
    except (TypeError, ValueError) as exc:
        return {"status": "error", "error": f"Invalid dt_ms: {exc}"}

    if dt <= 0.0:
        return {"status": "error", "error": "dt_ms must be > 0."}

    if isinstance(action, dict):
        accel = float(action.get("accel", action.get("torque", 0.0)))
    elif isinstance(action, (list, tuple)) and action:
        accel = float(action[0])
    else:
        try:
            accel = float(action)
        except (TypeError, ValueError) as exc:
            return {"status": "error", "error": f"Invalid action: {exc}"}

    dt_s = dt / 1000.0
    vel = _SIM_STATE["velocity"] + accel * dt_s
    pos = _SIM_STATE["position"] + vel * dt_s

    _SIM_STATE["step_count"] += 1
    _SIM_STATE["sim_time_ms"] += dt
    _SIM_STATE["velocity"] = vel
    _SIM_STATE["position"] = pos

    risk_score = min(1.0, abs(vel) / 10.0)

    return {
        "status": "ok",
        "step": _SIM_STATE["step_count"],
        "dt_ms": dt,
        "sim_time_ms": round(_SIM_STATE["sim_time_ms"], 3),
        "action_applied": accel,
        "observation": {
            "position": round(pos, 6),
            "velocity": round(vel, 6),
            "risk_score": round(risk_score, 4),
        },
        "done": False,
    }
