---
name: qnx-trace-analysis
description: Ingest, analyze, and compare QNX tracelogger (.kev / traceprinter) captures for latency, jitter, priority inversion, and CPU hogs.
---

# QNX Trace Analysis Skill

## Trigger Rules
- Activate when analyzing `.kev` kernel traces, `traceprinter` logs, jitter spikes, priority inversions, or before/after performance regressions.

## MCP Tools Used
- `qnx_rt_trace_ingest`
- `qnx_rt_analyze`
- `qnx_rt_schedulability`
- `qnx_rt_budget_check`
- `qnx_rt_compare`
- `qnx_rt_report`

## Workflow Steps
1. Ingest the trace (`traceprinter` text/CSV or JSON fixture) with `qnx_rt_trace_ingest`.
2. Run targeted analyses via `qnx_rt_analyze` (latency histogram, jitter, preemption, IPC blocking, mutex contention, CPU utilization).
3. Check schedulability (`qnx_rt_schedulability`) and timing budgets (`qnx_rt_budget_check`).
4. Compare baseline vs candidate traces with `qnx_rt_compare` and generate HTML/SVG evidence via `qnx_rt_report`.

## Evidence Requirements
- Attach `qnx_rt_report` output and budget check verdict to `~/.qnx_kit/ledger.jsonl`.
- Always preserve `TIMING_CAVEAT: QEMU timing is relative only` on QEMU-captured traces.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
