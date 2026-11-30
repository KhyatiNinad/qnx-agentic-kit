# T24: Port Laya Platt Fallback

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `porting`
- **Difficulty:** `medium`
- **Timing Sensitive:** `false`

## Objective
Implement deterministic Platt calibration fallback in libladecide when USE_ONNXRUNTIME is not defined.

## Acceptance Criteria
- Compiles without ORT
- #ifdef USE_ONNXRUNTIME hook
- Deterministic output

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
