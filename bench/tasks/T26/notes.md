# T26: Tollgate Assurance Case

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `tollgate`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Assemble a GSN assurance case using qnx_assurance_case linking lint, RTA, tests, and timing grade evidence.

## Acceptance Criteria
- All G1-G4 claims evaluated
- Completeness score >= 0.8
- Attaches timing_caveat if Grade C

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
