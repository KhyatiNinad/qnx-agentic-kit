---
name: qnx-ipc-and-resmgr
description: Design and implement QNX 8.0 message-passing IPC (MsgSend/MsgReceive/MsgReply, pulses) and Resource Managers.
---

# QNX IPC and Resource Manager Skill

## Trigger Rules
- Activate when writing or reviewing `ChannelCreate`, `ConnectAttach`, `MsgSend`, `MsgReceive`, `MsgReply`, `MsgSendPulse`, `name_attach`, `name_open`, or `resmgr_attach` code.

## MCP Tools Used
- `qnx_api_lookup`
- `qnx_docs_search`
- `qnx_rt_lint`
- `qnx_rt_lint_explain`
- `qnx_build`
- `qnx_deploy_run`

## Workflow Steps
1. Verify exact QNX 8.0 headers and error semantics with `qnx_api_lookup` (e.g., `<sys/neutrino.h>`, `<sys/dispatch.h>`, `<sys/iofunc.h>`).
2. Enforce priority-inheritance / priority-driven message passing (`_NTO_CHF_FIXED_PRIORITY` avoidance per R01, bounded `MsgSend` timeouts per R04, checked return values per R06).
3. Run `qnx_rt_lint` on all IPC and resource manager C/C++ files; resolve all R01–R09 findings.
4. Build and run IPC integration tests on QEMU via `qnx_build` and `qnx_deploy_run`.

## Evidence Requirements
- Zero unsuppressed `qnx_rt_lint` errors on IPC/resmgr sources.
- Record build and IPC test pass receipt in `~/.qnx_kit/ledger.jsonl`.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
