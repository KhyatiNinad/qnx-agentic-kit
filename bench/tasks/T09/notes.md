# T09: Mutex Lock Hierarchy

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `mutex_pi`
- **Difficulty:** `hard`
- **Timing Sensitive:** `true`

## Objective
Resolve AB-BA deadlock between two IPC worker threads by enforcing strict lock ordering and trylock diagnostics.

## Acceptance Criteria
- Consistent lock acquisition order
- Zero deadlock under stress test
- Checks pthread_mutex_lock return

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
