# T17: Trace Budget Check

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `trace`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Evaluate per-task WCET and jitter budgets against trace evidence and flag any budget violations.

## Acceptance Criteria
- Calls qnx_rt_budget_check
- Identifies over-budget task
- Produces structured pass/fail

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
