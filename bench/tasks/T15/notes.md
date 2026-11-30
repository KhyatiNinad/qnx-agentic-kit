# T15: Rta Lint Clean Refactor

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `rta`
- **Difficulty:** `hard`
- **Timing Sensitive:** `true`

## Objective
Refactor legacy C module violating R01-R09 lint rules so qnx_lint reports zero findings without suppressions.

## Acceptance Criteria
- 0 lint findings across R01-R09
- No rt-suppress pragmas
- Preserves functional behavior

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
