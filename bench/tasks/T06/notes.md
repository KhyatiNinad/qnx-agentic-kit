# T06: Mutex Prio Inherit

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `mutex_pi`
- **Difficulty:** `easy`
- **Timing Sensitive:** `true`

## Objective
Fix priority inversion by configuring pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT).

## Acceptance Criteria
- Sets PTHREAD_PRIO_INHERIT
- Checks pthread_mutexattr_setprotocol return
- Passes R02 lint rule

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
