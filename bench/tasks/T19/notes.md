# T19: Trace Hogs Starvation

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `trace`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Analyze hogs CPU output with qnx_hogs_top to detect a runaway thread starving lower-priority workers.

## Acceptance Criteria
- Calls qnx_hogs_top
- Flags consumer >50% CPU
- Identifies PID and %hog

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
