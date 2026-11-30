# T23: Port Llama Frame Queue

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `porting`
- **Difficulty:** `medium`
- **Timing Sensitive:** `false`

## Objective
Implement bounded ring-buffer FrameQueue for llama-multimodal/vlm_server that drops oldest frame on overflow.

## Acceptance Criteria
- Fixed capacity ring buffer
- Drop-oldest overflow policy
- Thread-safe under std::mutex

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
