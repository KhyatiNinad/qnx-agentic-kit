---
name: qnx-gate
description: Evaluate QNX 8.0 CI/Tollgate readiness (RT lint, build, RTA budgets, and ledger attestation).
---

# /qnx-gate

Run the full QNX CI/Tollgate verification:
1. Run `qnx_rt_lint`, `qnx_build`, and `qnx_rt_budget_check`.
2. Evaluate pass/fail with `qnx_ci_gate_eval` and `qnx_assurance_case`.
3. Verify `~/.qnx_kit/ledger.jsonl` via `qak ledger verify` and generate attestation via `qak attest`.
