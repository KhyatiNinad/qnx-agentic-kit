---
name: qnx-journey
description: Guide end-to-end QNX 8.0 engineering journeys from architecture & scaffolding through RT lint, QEMU verification, and evidence bundling.
---

# QNX Journey Skill

## Trigger Rules
- Activate when the user asks for an end-to-end QNX workflow, multi-phase feature delivery, or guided progression from design to verified release.

## MCP Tools Used
- `qnx_env_check`
- `qnx_docs_search`
- `qnx_scaffold_project`
- `qnx_rt_lint`
- `qnx_build`
- `qnx_target_up` / `qnx_deploy_run`
- `qnx_rt_trace_ingest` / `qnx_rt_analyze` / `qnx_rt_schedulability` / `qnx_rt_budget_check`
- `qnx_rt_report` / `qnx_ci_gate_eval`

## Workflow Steps
1. **Preflight:** Run `qnx_env_check` (`qak doctor`) and ground QNX system-call choices with `qnx_docs_search` or `qnx_api_lookup`.
2. **Design & Scaffold:** Select channel/mutex/priority architecture (`qnx_scaffold_project` for `rt_loop`, `ipc_server`, `resmgr`, or `ort_worker`).
3. **RT Lint Gate:** Run `qnx_rt_lint` (`qak lint --changed`) and resolve all `R01`–`R09` errors before building (or document `// rt-suppress:RXX`).
4. **Build & Execute:** Cross-compile with `qnx_build` and deploy/run under target supervision via `qnx_deploy_run`. High-risk `L3` operations require a valid HMAC token from `qak approve <action>`.
5. **Evidence & Release:** Ingest traces (`qnx_rt_trace_ingest`), run schedulability/budget checks (`qnx_rt_schedulability`, `qnx_rt_budget_check`), generate report (`qnx_rt_report`), evaluate CI gate (`qnx_ci_gate_eval`), and package with `qak bundle`.

## Failure Modes & Fallbacks
- **SDP / Compiler Missing (`status: unavailable`):** Source `$QNX_ROOT/qnxsdp-env.sh`; do not fake pass or fall back to host `gcc` binaries for QNX evidence.
- **No KVM / QEMU TCG Only:** Downgrade timing evidence to **Grade C** (`TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade`) and block release-grade hardware claims in `qnx_ci_gate_eval`.
- **Target OOM on Large ONNX/LLM Models:** Increase QEMU RAM (`QNX_QEMU_RAM_MB=4096`) and ensure `mlockall` fits within available memory.

## Evidence Requirements
- Complete SHA-256 ledger chain covering lint, build, run, budget check, and trace report matched to current `tree_hash`.
- Scrub credentials (`qak scrub`) before generating `qak bundle` or `qak attest`.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
