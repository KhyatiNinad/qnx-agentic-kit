# qnx-agentic-kit (`qnx-kit` / `qak`)

> **Trademark Notice:** `"QNX"` is a descriptive term only. This project is not affiliated with, sponsored by, or endorsed by BlackBerry Limited or QNX Software Systems.

**An agentic engineering harness, static RT lint engine, target runner, evidence verifier, and governance kit for QNX Neutrino RTOS 8.0 development.**

---

## Overview & Current Status

`qnx-agentic-kit` provides a uniform safety, build, and trace-evidence layer across AI coding harnesses (`claude`, `cursor`, `codex`, `copilot`, `antigravity`, `opencode`, `gemini-cli`):

- **Implemented & Verified:**
  - **41 MCP Tools** exposed over JSON-RPC stdio (`mcp/qnx_kit_server/server.py`) across Core Environment/Jobs + Modules **M1–M12** (`qnx_tool_audit` verified).
  - **`qak` CLI** (`doctor`, `install`, `lint`, `ledger`, `attest`, `scrub`, `approve`, `bundle`, `replay`, `config`) with OS file-locked SHA-256 hash-chained evidence ledger and single-use HMAC-SHA256 `L3` approval nonces.
  - **Build Adapters (`M4`)**: C/C++ (CMake/Make), Rust (`Cargo.toml`), and Python (`pyproject.toml`/`setup.py`), plus starter templates under `m02_scaffold/templates/*`.
  - **Live `.kev` Evidence & C Probe (`M5`)**: `qnx_rt_capture_kev()` (`tracelogger` + `traceprinter`), `qnx_rt_probe.c`, 6 trace analyses, fixed-priority RTA schedulability, budget checking, HTML/JSON reports, and Grade A/B/C timing classification.
  - **QNX-Bench & Packager:** 28 tasks (`T01`–`T28`), `bench/report_matrix.py` (7-harness matrix), and `installers/package_kit.py` standalone bundle packager.

---

## Architecture & Flow Diagrams

### Harness, Hook, MCP & Target Architecture

```mermaid
flowchart LR
  subgraph Host["AI Harness & Host (Windows / WSL2 / Linux / macOS)"]
    H["Harnesses: Claude / Cursor / Codex / Copilot / AGY / OpenCode / Gemini CLI"]
    HK["Hooks H1-H8 (hooks/qnx-kit-hook.sh -> hooks/policy/*.py)"]
    CLI["qak CLI (doctor / lint / approve / ledger / bundle / replay)"]
    MCP["qnx-kit MCP Server (41 tools, M1-M12 + Jobs)"]
    H -->|"Pre/Post Tool & Shell Events"| HK
    H -->|"JSON-RPC stdio (qnx_kit_server.server)"| MCP
    HK -->|"HMAC Nonce / Ledger"| CLI
  end

  subgraph Target["QNX 8.0 Target (QEMU or Hardware)"]
    QEMU["QEMU x86_64 / aarch64le (SSH :2222)"]
    APPS["Cross-compiled Binaries (qcc / q++ / CMake)"]
    TRACE["tracelogger -> .kev -> traceprinter"]
    QEMU --> APPS --> TRACE
  end

  MCP -->|"M4 Build / SSH / SCP"| QEMU
  TRACE -->|"M5 Ingest & RTA"| MCP
  MCP -->|"SHA-256 Chain"| LEDGER["~/.qnx_kit/ledger.jsonl"]
```

### Verification & Stop-Gate Flow (`/qnx-verify` / `H4`–`H5`–`H8`)

```mermaid
sequenceDiagram
  participant Agent as AI Agent Harness
  participant Hooks as Policy Hooks (H2/H3/H4/H5/H8)
  participant MCP as qnx-kit MCP Server
  participant Target as QNX 8.0 Target

  Agent->>Hooks: Edit C/C++ source (H2 post_edit)
  Hooks-->>Agent: Run M3 R01-R09 RT lint
  Agent->>Hooks: Invoke qnx_deploy_run (H4/H8)
  Hooks->>Hooks: Verify policy L0-L3 + HMAC nonce (L3 hw:*)
  Hooks->>MCP: Allow tool call
  MCP->>Target: Deploy & execute under timeout
  Target-->>MCP: stdout + traceprinter / .kev output
  MCP->>MCP: M5 ingest, RTA, budget check, Grade A/B/C tag
  Agent->>Hooks: Complete task (H5 stop_gate)
  Hooks-->>Agent: Block unless tree_hash matches fresh lint + budget receipt
```

---

## Prerequisites & Setup

- **Python:** 3.10+ (stdlib-only for CLI, hooks, and MCP server; zero third-party runtime dependencies).
- **QNX SDP 8.0:** Source `qnxsdp-env.sh` before building/deploying to targets:
  ```bash
  source ~/qnx800/qnxsdp-env.sh
  python3 qnx-agentic-kit/cli/qak doctor --json
  ```
- **QNX `apk` packages (for AI/ML target workloads):** Install official `onnxruntime` and `llama.cpp` packages directly on QNX 8.0 rather than compiling from source. Default QEMU memory can be sized via `QNX_QEMU_RAM_MB=4096`.

---

## Installation & Verification

### 1. Generate Harness Configuration

Always run from the `qnx-agentic-kit` directory (or add `mcp` to `PYTHONPATH`):

```bash
# Preview configs for all 7 harnesses
python3 cli/qak install --client all --host linux --dry-run

# Install for Windows host running MCP inside WSL2
python3 cli/qak install --client antigravity --host wsl

# Verify all generated adapter configs
python3 harnesses/_base/verify.py
```

Manual MCP server stdio entrypoint:

```bash
PYTHONPATH=mcp python3 -m qnx_kit_server.server
```

### 2. Run Self-Tests & Codelab

```bash
python3 -m unittest tests/test_qak_security_and_mcp.py -v
python3 bench/seeded_faults/w1/run_w1_recall.py --include-fixtures
bash codelab/test.sh
```

---

## Reference Catalog

### MCP Tool Groups (41 Tools)

| Group | Tools |
|---|---|
| **Core** (2) | `qnx_env_check`, `qnx_version` |
| **Jobs** (2) | `qnx_job_status`, `qnx_job_cancel` |
| **M1 Docs** (5) | `qnx_docs_search`, `qnx_api_lookup`, `qnx_docs_fetch`, `qnx_explain_error`, `qnx_utility_usage` |
| **M2 Scaffold** (2) | `qnx_scaffold_project` (`rt_loop`, `ipc_server`, `resmgr`, `ort_worker`), `qnx_scaffold_resmgr` |
| **M3 RT Lint** (2) | `qnx_rt_lint`, `qnx_rt_lint_explain` |
| **M4 Build/Run** (7) | `qnx_target_up`, `qnx_target_down`, `qnx_target_status`, `qnx_build`, `qnx_deploy_run`, `qnx_get_crash`, `qnx_logs` |
| **M5 Evidence** (6) | `qnx_rt_trace_ingest`, `qnx_rt_analyze`, `qnx_rt_schedulability`, `qnx_rt_budget_check`, `qnx_rt_compare`, `qnx_rt_report` |
| **M6 Introspect** (3) | `qnx_pidin_parse`, `qnx_slay_check`, `qnx_hogs_top` |
| **M7 Ports** (2) | `qnx_port_audit`, `qnx_port_patch_check` |
| **M8 Image/Sec** (2) | `qnx_ifs_audit`, `qnx_secpol_check` |
| **M9 Inference** (2) | `qnx_infer_benchmark`, `qnx_ort_worker_check` |
| **M10 Sim** (2) | `qnx_sim_bridge_status`, `qnx_sim_step` |
| **M11 Assurance** (2) | `qnx_assurance_case`, `qnx_ci_gate_eval` |
| **M12 Quality** (2) | `qnx_mcp_health`, `qnx_tool_audit` |

### `qak` CLI Commands

- `qak doctor [--brief] [--json]` — Inspect QNX SDP, `qcc`, QEMU, KVM/WHPX, and utilities (exits `1` if critical SDP/compiler checks fail).
- `qak install --client <claude|cursor|codex|copilot|antigravity|opencode|gemini-cli|all> --host <wsl|linux|mac|windows> [--dry-run]`
- `qak lint <paths...> [--changed] [--json] [--strict-warnings]` — Run `R01`–`R09` RT lint offline.
- `qak approve issue --action <op> [--ttl-seconds 3600]` / `qak approve <action>` — Mint single-use HMAC-SHA256 tokens (`L3` target actuation).
- `qak ledger status|verify` — Inspect and verify OS-locked hash-chained ledger.
- `qak scrub <path>` — Redact credentials/tokens before bundling.
- `qak bundle` / `qak replay <bundle>` — Seal and verify offline evidence archives (Zip Slip protected).
- `qak attest` — Generate build/PR attestation JSON.

### RT Lint Rules (`R01`–`R09`)

- `R01`: `_NTO_CHF_FIXED_PRIORITY` disables priority inheritance on QNX channels.
- `R02`: `PTHREAD_PRIO_NONE` disables mutex priority inheritance.
- `R03`: Dynamic heap allocation (`malloc`/`new`/`free`) inside hot loops or `// rt:hot`.
- `R04`: Unbounded `MsgSend()` without `TimerTimeout()`.
- `R05`: Non-periodic `sleep()`/`usleep()` inside control loops.
- `R06`: Unchecked return codes on QNX kernel calls.
- `R07`: `pthread_create()` missing explicit `SCHED_FIFO` / priority attributes.
- `R08`: Missing `mlockall(MCL_CURRENT | MCL_FUTURE)`.
- `R09`: Blocking `printf`/`stdio` or filesystem I/O in hot paths.
- Inline suppression: place `// rt-suppress:R03` on the finding line or immediately above it.

### Timing Evidence Grades

- **Grade A:** Bare-metal physical QNX hardware target.
- **Grade B:** KVM/hypervisor hardware-accelerated virtualization.
- **Grade C:** QEMU TCG / host simulator / synthetic fixture — **must carry** `TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade`.

---

## License & Attribution

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
