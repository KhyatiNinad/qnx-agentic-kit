---
name: qnx-lint
description: Run QNX 8.0 RT static lint engine (Rules R01-R09) on C/C++ source files.
---

# /qnx-lint

Run real-time static analysis on the specified C/C++ files or directory:
1. Invoke `qnx_rt_lint` on target files.
2. For each active finding, explain the RT hazard via `qnx_rt_lint_explain` and propose a minimal fix.
3. Record the lint receipt in `~/.qnx_kit/ledger.jsonl`.
