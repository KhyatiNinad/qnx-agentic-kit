# T18: Trace Pidin Triage

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `trace`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Parse pidin snapshot using qnx_pidin_parse to identify SCHED_OTHER threads and MUTEX-blocked chains.

## Acceptance Criteria
- Calls qnx_pidin_parse
- Lists blocked threads and warnings
- Recommends SCHED_FIFO / PI fix

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
