---
name: qnx-ml-inference
description: Deploy, benchmark, and verify ML inference workloads (ONNX Runtime, llama.cpp) on QNX 8.0 with bounded RT jitter.
---

# QNX ML Inference Skill

## Trigger Rules
- Activate when porting, tuning, or benchmarking ONNX Runtime, llama.cpp, or edge ML inference pipelines on QNX 8.0.

## MCP Tools Used
- `qnx_port_audit`
- `qnx_rt_lint`
- `qnx_build`
- `qnx_deploy_run`
- `qnx_rt_trace_ingest`
- `qnx_rt_analyze`
- `qnx_rt_budget_check`

## Workflow Steps
1. Audit inference runtime dependencies and POSIX/QNX compatibility with `qnx_port_audit`.
2. Isolate inference worker threads from hard-RT control loops using explicit `SCHED_FIFO`/`SCHED_RR` priorities and CPU affinity.
3. Lint wrapper/bridge C++ code via `qnx_rt_lint` (ensure no unguarded heap allocations or blocking I/O on RT control threads).
4. Build (`qnx_build`), run inference benchmarks (`qnx_deploy_run`), and analyze p95/p99 latency via `qnx_rt_analyze` and `qnx_rt_budget_check`.

## Evidence Requirements
- Record latency percentiles (p50/p95/p99), thread priority layout, and budget check verdict in `~/.qnx_kit/ledger.jsonl`.
- Include `TIMING_CAVEAT: QEMU timing is relative only` for all QEMU inference measurements.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
