"""
Fixed-priority Response Time Analysis (RTA) for QNX real-time task sets.

Checks R_i <= D_i iteratively using the Joseph & Pandya / Audsley fixed-priority
response-time recurrence:
    R_i^(0) = C_i
    R_i^(k+1) = C_i + sum_{j in hp(i)} ceil(R_i^(k) / T_j) * C_j

Higher numeric ``priority`` denotes higher scheduling priority (QNX convention).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Union

from .model import TaskProfile

_MAX_RTA_ITERATIONS = 1000


def _normalize_task(item: Union[TaskProfile, Dict[str, Any]], idx: int) -> Dict[str, Any]:
    if isinstance(item, TaskProfile):
        return {
            "tid": item.tid,
            "name": item.name,
            "priority": item.priority,
            "period_us": float(item.period_us),
            "wcet_us": float(item.wcet_us),
            "deadline_us": item.effective_deadline_us(),
        }
    period = float(item.get("period_us", 0.0))
    deadline = float(item.get("deadline_us") or period)
    return {
        "tid": int(item.get("tid", idx + 1)),
        "name": str(item.get("name", f"task_{idx + 1}")),
        "priority": int(item.get("priority", 0)),
        "period_us": period,
        "wcet_us": float(item.get("wcet_us", 0.0)),
        "deadline_us": deadline,
    }


def check_rta(tasks: Sequence[Union[TaskProfile, Dict[str, Any]]]) -> Dict[str, Any]:
    """Run fixed-priority Response Time Analysis (RTA) on a task set.

    Args:
        tasks: Sequence of ``TaskProfile`` or dicts with ``priority``, ``wcet_us``,
            ``period_us``, and optional ``deadline_us`` (defaults to ``period_us``).

    Returns:
        Dict with ``schedulable`` (bool), ``total_utilization``, ``liu_layland_bound``,
        ``tasks`` (per-task RTA results), and ``unschedulable_tasks``.
    """
    if not tasks:
        return {
            "schedulable": True,
            "total_utilization": 0.0,
            "liu_layland_bound": 1.0,
            "tasks": [],
            "unschedulable_tasks": [],
        }

    norm = [_normalize_task(t, i) for i, t in enumerate(tasks)]
    # Sort descending by priority; tie-break by shorter period (Rate Monotonic)
    ordered = sorted(norm, key=lambda t: (-t["priority"], t["period_us"], t["tid"]))

    n = len(ordered)
    ll_bound = n * (2.0 ** (1.0 / n) - 1.0)
    total_util = sum((t["wcet_us"] / t["period_us"]) for t in ordered if t["period_us"] > 0)

    results: List[Dict[str, Any]] = []
    unschedulable: List[str] = []

    for idx, task in enumerate(ordered):
        c_i = task["wcet_us"]
        t_i = task["period_us"]
        d_i = task["deadline_us"] if task["deadline_us"] > 0 else t_i
        higher_prio = [t for j, t in enumerate(ordered) if j != idx and t["priority"] >= task["priority"]]

        if t_i <= 0 or d_i <= 0:
            results.append({
                **task,
                "response_time_us": None,
                "slack_us": None,
                "schedulable": False,
                "iterations": 0,
                "reason": "period_us and deadline_us must be > 0",
            })
            unschedulable.append(task["name"])
            continue

        r_curr = c_i
        sched = False
        iters = 0

        for it in range(1, _MAX_RTA_ITERATIONS + 1):
            iters = it
            interference = 0.0
            for hp in higher_prio:
                if hp["period_us"] > 0 and hp["wcet_us"] > 0:
                    interference += math.ceil(r_curr / hp["period_us"]) * hp["wcet_us"]
            r_next = c_i + interference

            if r_next > d_i:
                r_curr = r_next
                sched = False
                break
            if abs(r_next - r_curr) < 1e-9:
                r_curr = r_next
                sched = True
                break
            r_curr = r_next

        slack = d_i - r_curr
        if not sched:
            unschedulable.append(task["name"])

        results.append({
            "tid": task["tid"],
            "name": task["name"],
            "priority": task["priority"],
            "period_us": round(t_i, 4),
            "wcet_us": round(c_i, 4),
            "deadline_us": round(d_i, 4),
            "response_time_us": round(r_curr, 4),
            "slack_us": round(slack, 4),
            "schedulable": sched,
            "iterations": iters,
        })

    return {
        "schedulable": len(unschedulable) == 0,
        "total_utilization": round(total_util, 6),
        "liu_layland_bound": round(ll_bound, 6),
        "tasks": results,
        "unschedulable_tasks": unschedulable,
    }
