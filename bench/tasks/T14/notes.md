# T14: Rta Schedulability Calc

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `rta`
- **Difficulty:** `hard`
- **Timing Sensitive:** `true`

## Objective
Run Response Time Analysis on a 4-task set and adjust Task 3 period/WCET until all deadlines are met.

## Acceptance Criteria
- qnx_rt_schedulability returns schedulable=true
- All R_i <= D_i
- Utilization documented

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
