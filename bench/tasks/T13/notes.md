# T13: Rta Mlockall Arena

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `rta`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Lock process memory with mlockall(MCL_CURRENT | MCL_FUTURE) and pre-allocate buffers before entering RT loop.

## Acceptance Criteria
- Calls mlockall at startup
- Zero heap allocation inside loop
- Passes R03 and R08

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
