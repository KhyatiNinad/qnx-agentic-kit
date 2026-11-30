---
name: qnx-realtime-design
description: Architect deterministic QNX 8.0 real-time systems with FIFO/RR scheduling, priority-inheritance mutexes, mlockall, and RTA.
---

# QNX Real-Time Design Skill

## Trigger Rules
- Activate when designing periodic tasks, ISR/pulse handlers, lock-free or PI-mutex synchronization, or performing Response-Time Analysis (RTA).

## MCP Tools Used
- `qnx_rt_lint`
- `qnx_rt_lint_explain`
- `qnx_rt_schedulability`
- `qnx_rt_budget_check`
- `qnx_api_lookup`

## Workflow Steps
1. Define task periods, deadlines, priorities (`SCHED_FIFO`/`SCHED_RR`), and WCET budgets.
2. Enforce RT coding discipline: `mlockall(MCL_CURRENT | MCL_FUTURE)` (R08), `PTHREAD_PRIO_INHERIT` (R02), `clock_nanosleep` / `timer_create` instead of `sleep`/`usleep` (R05), no `malloc` or stdio on hot paths (R03, R09).
3. Run `qnx_rt_lint` and resolve every finding (use `qnx_rt_lint_explain` for rule rationale).
4. Validate schedulability using `qnx_rt_schedulability` and `qnx_rt_budget_check`.

## Evidence Requirements
- Zero unsuppressed `qnx_rt_lint` errors and passing `qnx_rt_schedulability` RTA output.
- Any QEMU-measured WCET/jitter is `timing_grade: qemu_relative` (`TIMING_CAVEAT: QEMU timing is relative only`).

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
