---
name: qnx-ci-gates
description: Configure and evaluate deterministic QNX 8.0 CI/CD quality, RT lint, and Tollgate verification gates.
---

# QNX CI Gates Skill

## Trigger Rules
- Activate when setting up CI pipelines, PR gates, release readiness checks, or evaluating Tollgate pass/fail criteria.

## MCP Tools Used
- `qnx_ci_gate_eval`
- `qnx_rt_lint`
- `qnx_build`
- `qnx_rt_budget_check`
- `qnx_rt_compare`

## Workflow Steps
1. Run `qnx_rt_lint` across modified C/C++ files and fail on unsuppressed errors (R01–R09).
2. Execute `qnx_build` for target architectures (`x86_64`, `aarch64`).
3. Run `qnx_rt_budget_check` and `qnx_rt_compare` against baseline traces to detect latency/jitter regressions.
4. Evaluate overall gate status with `qnx_ci_gate_eval` and emit PR attestation via `qak attest`.

## Evidence Requirements
- Gate verdict must include lint finding count, build exit status, budget check pass/fail, and `qak bundle` artifact hash.
- `TIMING_CAVEAT: QEMU timing is relative only` must be attached to CI trace comparisons.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
