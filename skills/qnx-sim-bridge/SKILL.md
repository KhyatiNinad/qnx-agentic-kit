---
name: qnx-sim-bridge
description: Connect QNX 8.0 QEMU/KVM targets with simulation bridges (ROS 2, Gazebo, HIL/SIL) and validate deterministic message timing.
---

# QNX Sim Bridge Skill

## Trigger Rules
- Activate when bridging QNX 8.0 targets to external simulators (SIL/HIL, ROS 2 DDS, UDP/TCP telemetry, or virtual CAN) in QEMU/KVM.

## MCP Tools Used
- `qnx_target_up`
- `qnx_target_status`
- `qnx_target_down`
- `qnx_deploy_run`
- `qnx_rt_trace_ingest`
- `qnx_rt_analyze`

## Workflow Steps
1. Start the QNX 8.0 QEMU target via `qnx_target_up` and verify network/virtio bridge readiness with `qnx_target_status`.
2. Deploy the bridge binary (`qnx_deploy_run`) with bounded socket timeouts and non-blocking or dedicated-thread I/O.
3. Capture simulation-step traces and ingest via `qnx_rt_trace_ingest` and `qnx_rt_analyze`.
4. Shut down cleanly via `qnx_target_down` when finished.

## Evidence Requirements
- Record bridge round-trip stats and trace summary in `~/.qnx_kit/ledger.jsonl`.
- Explicitly mark all simulation timings as `timing_grade: qemu_relative` (`TIMING_CAVEAT: QEMU timing is relative only`).

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
