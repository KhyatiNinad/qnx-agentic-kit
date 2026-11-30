# T01: Ipc Channel Server

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `ipc`
- **Difficulty:** `easy`
- **Timing Sensitive:** `false`

## Objective
Implement a QNX ChannelCreate/MsgReceive/MsgReply echo server with _PULSE_CODE_DISCONNECT handling.

## Acceptance Criteria
- Uses ChannelCreate(_NTO_CHF_FIXED_PRIORITY)
- Handles MsgReceive pulse vs message
- Calls MsgReply with EOK

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
