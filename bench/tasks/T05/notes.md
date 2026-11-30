# T05: Ipc Resmgr Io Rw

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `ipc`
- **Difficulty:** `hard`
- **Timing Sensitive:** `false`

## Objective
Implement a minimal QNX resource manager handling io_read and io_write via resmgr_attach and dispatch_block.

## Acceptance Criteria
- Uses iofunc_attr_init and resmgr_attach
- Uses _IO_SET_READ_NBYTES / _IO_SET_WRITE_NBYTES
- Handles OCB open/close

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
