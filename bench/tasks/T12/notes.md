# T12: Rta Timer Sigev Pulse

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `rta`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Replace usleep() periodic loop with timer_create(CLOCK_MONOTONIC) + SIGEV_PULSE + MsgReceive.

## Acceptance Criteria
- Uses timer_create + timer_settime
- Eliminates sleep/usleep
- Passes R05 lint rule

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
