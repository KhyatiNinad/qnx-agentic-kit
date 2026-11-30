# T22: Port Ort Channel Server

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `porting`
- **Difficulty:** `hard`
- **Timing Sensitive:** `false`

## Objective
Guard QNX ChannelCreate/MsgReceive in detinfer/channel_server with #ifdef __QNXNTO__ and host fallback.

## Acceptance Criteria
- Uses #ifdef __QNXNTO__
- Host fallback compiles cleanly
- Passes qnx_port_patch_check

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
