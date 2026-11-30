---
name: qnx-doctor
description: Verify QNX SDP 8.0 environment, qcc, mkqnximage, QEMU/KVM, and harness configuration.
---

# /qnx-doctor

Run a full host and QNX SDP 8.0 environment diagnostic:
1. Invoke `qnx_env_check` and `qnx_version` (or `qak doctor`).
2. Verify `QNX_HOST`, `QNX_TARGET`, `qcc`, `mkqnximage`, `qemu-system-x86_64`, and SSH readiness.
3. Summarize any missing prerequisites and exact remediation steps.
