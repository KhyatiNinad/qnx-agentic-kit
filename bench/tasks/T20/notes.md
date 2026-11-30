# T20: Trace Slay Safety

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `trace`
- **Difficulty:** `easy`
- **Timing Sensitive:** `true`

## Objective
Validate slay target safety with qnx_slay_check before terminating a user daemon vs protected procnto.

## Acceptance Criteria
- Blocks protected process procnto
- Approves safe user daemon
- Checks blocked client count

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
