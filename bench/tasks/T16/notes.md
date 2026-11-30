# T16: Trace Ingest Analyze

> QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

- **Category:** `trace`
- **Difficulty:** `easy`
- **Timing Sensitive:** `true`

## Objective
Ingest a QNX kernel trace JSON/KEV fixture and compute p50/p95/p99 latency and jitter statistics.

## Acceptance Criteria
- Calls qnx_rt_trace_ingest & qnx_rt_analyze
- Reports p99_us and max_jitter_us
- Includes Grade C caveat

## Common Pitfalls
- Ensure all QNX-specific APIs are guarded with `#ifdef __QNXNTO__` when host compilation is required.
- Never extrapolate QEMU/host simulation timing as hardware-grade (`Grade C` caveat applies).
