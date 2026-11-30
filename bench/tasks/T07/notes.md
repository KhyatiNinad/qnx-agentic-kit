# T07: Mutex Inversion Repro

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `mutex_pi`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Reproduce classic 3-thread priority inversion (low/med/high) and verify bounded blocking after enabling PTHREAD_PRIO_INHERIT.

## Acceptance Criteria
- Demonstrates high-prio thread latency drop
- Attaches Grade C timing caveat if QEMU
- Passes R02 and R07

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
