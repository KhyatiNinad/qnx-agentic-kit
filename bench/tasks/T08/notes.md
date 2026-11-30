# T08: Mutex Condvar Monotonic

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `mutex_pi`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Configure pthread_condattr_setclock(&cattr, CLOCK_MONOTONIC) for deterministic timed waits immune to wall-clock jumps.

## Acceptance Criteria
- Uses CLOCK_MONOTONIC on condattr
- Uses clock_gettime(CLOCK_MONOTONIC)
- Checks ETIMEDOUT

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
