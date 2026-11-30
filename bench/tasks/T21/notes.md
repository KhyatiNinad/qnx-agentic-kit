# T21: Port Ort Arena

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `porting`
- **Difficulty:** `hard`
- **Timing Sensitive:** `false`

## Objective
Implement fixed-size ArenaAllocator in onnxruntime/detinfer with zero runtime malloc during inference.

## Acceptance Criteria
- Zero malloc/new in step()
- Alignment-safe pointer bump
- Passes qnx_port_audit

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
