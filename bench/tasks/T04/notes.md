# T04: Ipc Pulse Notification

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `ipc`
- **Difficulty:** `medium`
- **Timing Sensitive:** `false`

## Objective
Deliver asynchronous notifications from a worker thread to a channel server using MsgSendPulse with SIGEV_PULSE.

## Acceptance Criteria
- Initializes SIGEV_PULSE_INIT
- Uses MsgSendPulse at bounded priority
- Checks return status

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
