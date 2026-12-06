---
name: qnx-aports
description: Port open-source Linux packages to QNX OS 8.0 using Alpine aports (APKBUILD), minimal __QNXNTO__ patches, and QNX-safe compiler/linker hygiene.
---

# QNX 8.0 Alpine `aports` Porting Skill

## Trigger Rules
- Activate when packaging or porting an open-source C/C++/CMake/Autotools library to QNX 8.0 via `APKBUILD` or `abuild`.

## MCP Tools Used
- `qnx_port_audit` (36+ QNX 8.0 compatibility rules)
- `qnx_port_patch_check` (diff hygiene & security check)
- `qnx_build` (cross-compile with `qcc`, `cmake`, or `make`)
- `qnx_docs_search` / `qnx_api_lookup` (verify QNX 8.0 headers & libs)
- `qnx_deploy_run` / `qnx_get_crash` (verify built package/test binary on target)

## Core QNX 8.0 Porting Rules
1. **Networking (`-lsocket` & `io-sock`)**: QNX separates `socket()`/`bind()`/`connect()` into `libsocket`. Add `target_link_libraries(... PRIVATE socket)` or `LDFLAGS="$LDFLAGS -lsocket"`. Do not target `io-pkt` (removed in QNX 8.0).
2. **CPU Affinity**: Replace `sched_setaffinity()` / `pthread_setaffinity_np()` with `ThreadCtl(_NTO_TCTL_RUNMASK, ...)`.
3. **Removed QNX 7.x APIs**: Do not use Adaptive Partitioning (`SCHED_APS_*` / `SchedCtl`); removed in QNX OS 8.0.
4. **Event Loops**: Replace `<sys/epoll.h>`, `<sys/eventfd.h>`, `<sys/timerfd.h>` with `poll()`/`select()`, `ionotify()`, or `SIGEV_PULSE`.
5. **Minimal Guards**: Wrap unavoidable platform differences with `#ifdef __QNXNTO__` / `#ifndef __QNXNTO__` and validate unified diffs with `qnx_port_patch_check`.

## APKBUILD Checklist
- Source `qnxsdp-env.sh` on build host before cross-building.
- Set `arch="x86_64 aarch64"` as verified; pass `-DCMAKE_SYSTEM_NAME=QNX` for CMake.
- Run `qnx_port_audit` before generating patches, and run package self-tests on target via `qnx_deploy_run`.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
