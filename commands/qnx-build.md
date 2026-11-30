---
name: qnx-build
description: Cross-compile QNX 8.0 project or binary using qcc/CMake and record build evidence.
---

# /qnx-build

Build the QNX 8.0 project for the target architecture (`x86_64` or `aarch64`):
1. Run `qnx_rt_lint` on modified C/C++ sources.
2. Invoke `qnx_build` with the target `project_dir` and `arch`.
3. Report compiler output, binary path, and record build receipt in `~/.qnx_kit/ledger.jsonl`.
