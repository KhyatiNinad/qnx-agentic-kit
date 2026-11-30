---
name: qnx-trace
description: Ingest and analyze a QNX .kev / traceprinter capture for latency, jitter, and IPC blocking.
---

# /qnx-trace

Analyze a QNX kernel trace capture:
1. Ingest the trace with `qnx_rt_trace_ingest`.
2. Run `qnx_rt_analyze` (latency, jitter, preemption, IPC, mutex, CPU) and `qnx_rt_report`.
3. Include `TIMING_CAVEAT: QEMU timing is relative only` if captured on QEMU.
