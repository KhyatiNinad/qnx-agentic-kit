# T10: Mutex Vs Ringbuf

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `mutex_pi`
- **Difficulty:** `hard`
- **Timing Sensitive:** `true`

## Objective
Replace mutex-guarded heap queue in audio/sensor hot path with a pre-allocated SPSC lock-free ring buffer.

## Acceptance Criteria
- Zero malloc/free in hot path
- Passes R03 and R02
- Memory barriers / atomic indices

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
