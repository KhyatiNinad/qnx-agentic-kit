# T28: Tollgate Ci Gate Release

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `tollgate`
- **Difficulty:** `medium`
- **Timing Sensitive:** `true`

## Objective
Run qnx_ci_gate_eval in release_mode=True; verify Grade C blocks release while Grade A/B passes.

## Acceptance Criteria
- Blocks Grade C in release_mode
- Passes Grade A/B in release_mode
- Zero critical lint findings

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
