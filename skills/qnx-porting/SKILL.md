---
name: qnx-porting
description: Port Linux/POSIX C/C++ libraries and applications to QNX Neutrino 8.0 (CMake/Autotools/Meson, qcc, POSIX gaps).
---

# QNX Porting Skill

## Trigger Rules
- Activate when porting Linux/POSIX projects to QNX 8.0, resolving `qcc`/`ntox86_64-g++`/`ntoaarch64-g++` compiler/linker errors, or auditing `epoll`/`eventfd`/`pthread` compatibility.

## MCP Tools Used
- `qnx_port_audit`
- `qnx_port_patch_check`
- `qnx_api_lookup`
- `qnx_docs_search`
- `qnx_rt_lint`
- `qnx_build`

## Workflow Steps
1. Run `qnx_port_audit` on the target repository to detect Linux-only syscalls (`epoll`, `inotify`, `timerfd`, `glibc` extensions) and build-system gaps.
2. Look up QNX 8.0 POSIX/Neutrino equivalents via `qnx_api_lookup` and `qnx_docs_search` (e.g., `ionotify` / `select` / `io-sock` / `-lsocket`).
3. Apply minimal, upstream-friendly `#ifdef __QNXNTO__` patches and validate with `qnx_port_patch_check`.
4. Run `qnx_rt_lint` on modified sources and compile with `qnx_build`.

## Evidence Requirements
- Provide `qnx_port_audit` report, `qnx_port_patch_check` pass, and clean `qnx_build` log in `~/.qnx_kit/ledger.jsonl`.
- Never fabricate QNX header names or library flags; cite `qnx_api_lookup` `source_url`.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
