---
name: qnx-rta
description: Run Response-Time Analysis (RTA) and timing budget checks on QNX 8.0 task sets.
---

# /qnx-rta

Evaluate real-time schedulability and timing budgets:
1. Run `qnx_rt_schedulability` on the task table or ingested trace.
2. Run `qnx_rt_budget_check` against target deadline/jitter thresholds.
3. Report utilization, worst-case response times, and `timing_grade` (`TIMING_CAVEAT: QEMU timing is relative only`).
