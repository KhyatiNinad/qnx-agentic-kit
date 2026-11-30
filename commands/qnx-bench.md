---
name: qnx-bench
description: Run QNX-Bench evaluation tasks (T01-T28) and report pass@1, lint, and evidence metrics.
---

# /qnx-bench

Execute QNX-Bench tasks and verify results:
1. Run `python -m bench.runner` (with `--dry-run` or selected condition `C0`–`C5`).
2. Verify task outputs using `verify.py` and `qak ledger verify`.
3. Report `pass@1`, `lint_clean_rate`, `evidence_completeness`, and `timing_grade`.
