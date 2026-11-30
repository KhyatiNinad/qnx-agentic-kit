# T11: Rta Sched Fifo Assign

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `rta`
- **Difficulty:** `easy`
- **Timing Sensitive:** `true`

## Objective
Configure explicit SCHED_FIFO priorities for 3 periodic threads using Rate Monotonic priority assignment.

## Acceptance Criteria
- Assigns higher priority to shorter period
- Sets PTHREAD_EXPLICIT_SCHED
- Passes R07 lint rule

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
