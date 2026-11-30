# T27: Tollgate Ci Gate Dev

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `tollgate`
- **Difficulty:** `easy`
- **Timing Sensitive:** `true`

## Objective
Run qnx_ci_gate_eval in dev mode with Grade C QEMU evidence and verify gate_passed=True, release_ready=False.

## Acceptance Criteria
- gate_passed is True
- release_ready is False
- Includes Grade C warning

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
