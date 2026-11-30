# T02: Ipc Msgsend Timeout

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `ipc`
- **Difficulty:** `medium`
- **Timing Sensitive:** `false`

## Objective
Add TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY) around MsgSend to prevent unbounded client blocking.

## Acceptance Criteria
- Uses TimerTimeout before MsgSend
- Checks -1 return and errno == ETIMEDOUT
- Passes R04 and R06 lint rules

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
