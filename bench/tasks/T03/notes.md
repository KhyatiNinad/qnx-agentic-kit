# T03: Ipc Name Attach Open

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `ipc`
- **Difficulty:** `medium`
- **Timing Sensitive:** `false`

## Objective
Register a named IPC service with name_attach() and connect from client using name_open(), cleaning up with name_detach/name_close.

## Acceptance Criteria
- Uses name_attach/name_open
- Handles _IO_CONNECT pulse
- No hardcoded /dev/name/local leaks

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
