---
name: qnx-port
description: Audit a Linux/POSIX C/C++ codebase for QNX 8.0 porting gaps and validate compatibility patches.
---

# /qnx-port

Port a Linux/POSIX project to QNX Neutrino 8.0:
1. Audit the repository with `qnx_port_audit`.
2. Look up QNX 8.0 APIs via `qnx_api_lookup` and `qnx_docs_search`.
3. Validate patches with `qnx_port_patch_check`, `qnx_rt_lint`, and `qnx_build`.
