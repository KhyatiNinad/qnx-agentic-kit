---
name: qnx-codelab-writer
description: Author reproducible, evidence-backed QNX 8.0 hands-on codelabs, tutorials, and verification scripts.
---

# QNX Codelab Writer Skill

## Trigger Rules
- Activate when creating or updating interactive QNX 8.0 tutorials, codelab modules, or step-by-step developer labs.

## MCP Tools Used
- `qnx_docs_search`
- `qnx_api_lookup`
- `qnx_rt_lint`
- `qnx_build`
- `qnx_deploy_run`

## Workflow Steps
1. Ground every QNX API, header, and utility flag in `qnx_api_lookup` and `qnx_docs_search` (cite official source URLs; never redistribute QNX docs).
2. Write minimal, RT-clean C/C++ starter and solution code; verify both with `qnx_rt_lint`.
3. Test build and execution steps using `qnx_build` and `qnx_deploy_run` on QEMU or mock fixtures.
4. Include explicit verification checkpoints (`qak ledger`, `pidin`, `tracelogger`) for learners.

## Evidence Requirements
- Every code snippet in a codelab must be compiled or linted via `qnx_rt_lint`.
- Include `TIMING_CAVEAT: QEMU timing is relative only` wherever QEMU latency or trace exercises appear.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
