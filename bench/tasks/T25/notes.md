# T25: Port Cmake Audit

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `porting`
- **Difficulty:** `easy`
- **Timing Sensitive:** `false`

## Objective
Audit a Linux CMakeLists.txt + socket server for QNX 8.0 portability using qnx_port_audit and fix missing guards.

## Acceptance Criteria
- Guards Linux-only headers
- Links socket library on QNX
- qnx_port_audit readiness=ready

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
