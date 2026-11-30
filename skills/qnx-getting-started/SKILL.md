---
name: qnx-getting-started
description: Bootstrap QNX SDP 8.0 environment, verify host/target toolchain with qak doctor, and run first QEMU hello-world.
---

# QNX Getting Started Skill

## Trigger Rules
- Activate for first-time setup, `qnxsdp-env.sh` troubleshooting, `qak doctor` failures, harness MCP setup, or booting an initial QNX 8.0 QEMU image.

## MCP Tools Used
- `qnx_env_check`
- `qnx_version`
- `qnx_target_up`
- `qnx_target_status`
- `qnx_target_down`
- `qnx_build`
- `qnx_deploy_run`
- `qnx_docs_search`

## Workflow Steps
1. **Verify Toolchain:** Run `qnx_env_check` (or `python3 cli/qak doctor --json`) to check `QNX_HOST`, `QNX_TARGET`, `qcc`, `q++`, `mkqnximage`, `qemu-system-x86_64` / `qemu-system-aarch64`, KVM/WHPX availability, and SSH keys.
2. **Install Harness Integration:** Preview config via `python3 cli/qak install --client <claude|cursor|codex|copilot|antigravity|opencode|gemini-cli|all> --host <wsl|linux|mac|windows> --dry-run`, then write without `--dry-run`.
3. **Boot Target:** Start QNX QEMU via `qnx_target_up` (`QNX_QEMU_RAM_MB=4096` for ML workloads) and verify SSH responsiveness with `qnx_target_status`.
4. **First Build & Run:** Cross-compile a minimal C/CMake project (`qnx_build`) and execute remotely (`qnx_deploy_run`). Stop VM cleanly with `qnx_target_down`.

## Failure Modes & Fallbacks
- **Non-zero `qak doctor` exit:** `QNX_HOST` or `QNX_TARGET` unset — source `~/qnx800/qnxsdp-env.sh` before starting your IDE/harness or set `host="wsl"` in `qak install`.
- **WSL2 / Windows WHPX without Linux KVM:** Expect software TCG timing (**Grade C**). Never cite QEMU TCG latencies as real-time hardware benchmarks.
- **Permission Denied on Hook Script:** Ensure `chmod +x hooks/qnx-kit-hook.sh` and Python 3.10+ is on `PATH`.

## Evidence Requirements
- Record initial `qnx_env_check` / `qak doctor` status in `~/.qnx_kit/ledger.jsonl`.
- Attach `TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade` to any Grade C QEMU output.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
