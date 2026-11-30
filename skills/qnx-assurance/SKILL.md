---
name: qnx-assurance
description: Build structured GSN/safety assurance cases and link QNX 8.0 RT evidence receipts to system claims.
---

# QNX Assurance Skill

## Trigger Rules
- Activate when the user requests an assurance case, safety argument, GSN artifact, ISO 26262 / IEC 61508 evidence mapping, or claim-to-receipt traceability.

## MCP Tools Used
- `qnx_assurance_case`
- `qnx_rt_schedulability`
- `qnx_rt_budget_check`
- `qnx_rt_report`
- `qnx_rt_lint`

## Workflow Steps
1. Identify top-level safety/RT claims (e.g., bounded WCET, priority-inheritance mutexes, zero deadline misses).
2. Gather supporting artifacts: `qnx_rt_lint` clean report, `qnx_rt_schedulability` RTA output, and `qnx_rt_budget_check` results.
3. Generate or validate the structured assurance case with `qnx_assurance_case`.
4. Label any QEMU-derived timing evidence as `timing_grade: qemu_relative` (`TIMING_CAVEAT: QEMU timing is relative only`).

## Evidence Requirements
- All claims must reference SHA-256 ledger entries in `~/.qnx_kit/ledger.jsonl` (`qak ledger verify`).
- Never mark a claim `hardware_verified` using QEMU/KVM timing data.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
