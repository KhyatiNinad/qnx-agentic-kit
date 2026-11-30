---
name: qnx-debugging
description: Diagnose QNX 8.0 crashes, errnos, signals, core dumps, and runtime hangs using grounded docs and target logs.
---

# QNX Debugging Skill

## Trigger Rules
- Activate when debugging QNX runtime failures, `SIGSEGV`/`SIGBUS`/kernel faults, `errno` failures, `dumper` cores, or process hangs.

## MCP Tools Used
- `qnx_explain_error`
- `qnx_get_crash`
- `qnx_logs`
- `qnx_pidin_parse`
- `qnx_hogs_top`
- `qnx_api_lookup`

## Workflow Steps
1. Collect crash artifacts and system logs via `qnx_get_crash` and `qnx_logs`.
2. Inspect process/thread states and CPU usage with `qnx_pidin_parse` and `qnx_hogs_top` (look for `REPLY`/`SEND`/`MUTEX` blocked states).
3. Explain the errno, signal, or log signature using `qnx_explain_error` and verify expected API semantics with `qnx_api_lookup`.
4. Propose minimal fix, re-verify with `qnx_rt_lint` and `qnx_build`, and confirm crash resolution.

## Evidence Requirements
- Cite exact `errno`/signal/log lines from `qnx_get_crash` or `qnx_logs` and the `source_url` from `qnx_explain_error`.
- Record post-fix build and verification in `~/.qnx_kit/ledger.jsonl`.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
