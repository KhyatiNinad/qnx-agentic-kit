# `qnx-agentic-kit` (`qnx-kit` / `qak`)

**The Complete Agentic Engineering Kit for QNX Neutrino RTOS 8.0**  
*7 AI Coding Harnesses · 8 Deterministic Policy Hooks · 53 Hardened MCP Tools · Target C Runner & GDB/MI2 Crash Provenance · `.kev` Kernel Trace & RTA Evidence · Cryptographic Governance Ledger · 14 Canonical Skills · 30-Task `QNX-Bench`*

> **Trademark Notice:** `"QNX"` is a descriptive term only. This project is not affiliated with, sponsored by, or endorsed by BlackBerry Limited or QNX Software Systems.  
> **Timing Honesty (`Grade A/B/C`):** QEMU/TCG measurements carry `TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade`.

---

## Why `qnx-agentic-kit` Exists (Not Just Skills. Not Just an MCP.)

Standard AI coding assistants write C/C++ that looks clean on Linux — and silently breaks real-time determinism on **QNX OS 8.0**:
- `malloc()` / `new` inside hot control loops (unbounded page faults & heap latency)
- `MsgSend()` without `TimerTimeout()` (indefinite IPC priority-inversion stalls)
- `pthread_create()` missing `SCHED_FIFO`, missing `mlockall()`, or `PTHREAD_PRIO_NONE` mutexes
- Linux headers & syscalls (`<sys/epoll.h>`, `sched_setaffinity`, removed QNX 7.x APS APIs)
- Unbounded `ssh` shell commands that leak orphaned processes on QNX targets, overwrite running binaries (`ETXTBSY`), or pull stale core dumps with misleading backtraces.

**Skills alone** teach facts, but cannot stop bad edits or prevent orphaned target processes.  
**An MCP server alone** exposes tools, but vanishes when a teammate switches from Claude Code to Cursor, Codex, or Antigravity — and leaves no audit trail.

**`qnx-agentic-kit` unites the entire agentic stack into one cohesive, stdlib-first kit:**

| Layer | What `qnx-agentic-kit` Ships | Why It Wins |
|---|---|---|
| **1. Multi-Harness Adapter (`qak install`)** | One canonical source → native configs & hooks for **7 harnesses** (`claude`, `cursor`, `codex`, `copilot`, `antigravity`, `opencode`, `gemini-cli`) | Every engineer on a team gets identical QNX guardrails regardless of AI IDE/CLI (`7/7` verified by `harnesses/_base/verify.py`). |
| **2. Edit-Loop Safety Hooks (`H1`–`H8`)** | Session doctor (`H1`), post-edit RT lint (`H2`), pre-shell injection & `git add $QNX_TARGET` guard (`H3`), MCP guard (`H4`), stop-gate (`H5`), RT reminder (`H6`), secret redactor (`H7`), `L0`–`L3` autonomy & HMAC guard (`H8`) | Stops RT regressions and unsafe target commands *before* code ever compiles or touches hardware. |
| **3. Static QNX RT & Porting Analyzers (`M3`, `M7`, `M8`)** | **9 RT Lint Rules (`R01`–`R09`)** (`F1=1.000` on W1 seeded faults), **36+ Linux-to-QNX 8.0 Porting Rules (`PORT-001`..`036`)**, plus **IFS `.build` & `secpol` Audits** | Catches QNX microkernel determinism bugs, `io-pkt` → `io-sock` / APS migrations, and overly permissive IFS images offline. |
| **4. Zero-Orphan Target Runner & Verified Crash Provenance (`M4`)** | Target C helper (`qnx_kit_run.c`), `DCMD_DUMPER_NOTIFYEVENT`/`GETPATH`, GNU build-ID & PID provenance, `ntox86_64-gdb`/`ntoaarch64-gdb` MI2 backtraces, `/proc/<pid>/ctl` verified `qnx_process_stop`, `O_NOFOLLOW` file ops, QEMU + SSH-only AMI/board + Serial drivers | No raw target shell needed; timeouts leave zero orphans; stale/rebuilt cores are refused (`core_mismatch`); running binaries never hit `ETXTBSY`. |
| **5. Real-Time Kernel Trace & RTA Evidence (`M5`)** | Live `.kev` capture (`tracelogger` + `traceprinter`), `qnx_rt_probe.c`, **6 trace analyses**, fixed-priority **RTA schedulability**, YAML budget checks, **Mann-Whitney U + bootstrap CI** regression comparison, SVG/HTML reports, **Grade A/B/C** tagging | Replaces "it felt fast" with statistical timing proof and honest hardware-vs-QEMU caveats. |
| **6. Cryptographic Governance (`qak` CLI)** | Single-use **HMAC-SHA256 `L3` approval nonces** (`qak approve`), OS-locked **SHA-256 hash-chained `ledger.jsonl`** (`qak ledger verify`), credential scrubber (`qak scrub`), Zip-Slip-safe **offline bundles** (`qak bundle`/`replay`), and PR attestation (`qak attest`) | Every AI-assisted build, lint pass, and trace check is cryptographically linked and replayable offline. |
| **7. Knowledge, Scaffolding, Bench & Codelab** | **5 grounded doc tools (`M1`)**, **5 project scaffolds (`M2`)**, **4 AI/decision tools (`M9`)**, **14 canonical skills** (incl. `qnx-aports`), **4 specialist agents**, **30-task `QNX-Bench`**, and **20-min Codelab** | Ready for day-one onboarding, Linux-to-QNX porting, and deterministic ONNX/decision workloads. |

---

## Architecture

### Full Agentic Stack: Harnesses, Hooks, Hardened MCP Core & QNX 8.0 Targets

```mermaid
flowchart LR
  subgraph Host["Developer / CI Host (Linux / WSL2 / macOS / Windows)"]
    H["7 AI Harnesses\nClaude · Cursor · Codex · Copilot · Antigravity · OpenCode · Gemini CLI"]
    HK["Policy Hooks H1–H8\nR01–R09 RT Lint · Secret Guard · Shell Guard · L0–L3 HMAC Nonces"]
    CLI["qak CLI (Python Stdlib Only)\ndoctor · install · lint · approve · ledger · scrub · bundle · replay · attest"]
    MCP["qnx-kit MCP Server (53 Tools, Cooperative Cancel, QAK_WORKSPACE Confined)\nM1 Docs · M2 Scaffold · M3 Lint · M4 Build/Run/Crash · M5 .kev/RTA\nM6 Live Pidin/Hogs · M7 36+ Port Rules · M8 IFS/Secpol · M9 ORT/Decision · M10–M12"]
    H -->|"Pre/Post Edit, Shell, Stop"| HK
    H -->|"JSON-RPC stdio + structuredContent"| MCP
    HK -->|"HMAC Nonce / Hash Chain"| CLI
  end

  subgraph Target["QNX Neutrino RTOS 8.0 Target (QEMU · Hardware Board / AMI · Serial)"]
    RUNNER["qnx_kit_run (C Helper)\nsetpgid · waitid(WNOWAIT) · POSIX Timer\nDCMD_DUMPER_* · /proc/<pid>/ctl · O_NOFOLLOW"]
    DUMPER["dumper + slogger2 + pidin + hogs"]
    TRACE["tracelogger -> .kev -> traceprinter\nqnx_rt_probe.c + ORT / Decision Workers"]
    RUNNER --> DUMPER
  end

  MCP -->|"sdk_env + qcc JSON diags + Content-Addressed Deploy"| RUNNER
  MCP -->|"Verified Core + GDB/MI2 + Build-ID Check"| DUMPER
  TRACE -->|"M5 Ingest + RTA + Mann-Whitney U + Grade A/B/C"| MCP
  MCP -->|"SHA-256 Chain"| LEDGER["~/.qnx_kit/ledger.jsonl"]
```

### Closed-Loop Real-Time Verification & Crash Provenance Flow

```mermaid
sequenceDiagram
  participant Agent as AI Agent (Any of 7 Harnesses)
  participant Hooks as H2/H4/H5/H8 Hooks
  participant MCP as qnx-kit MCP (53 Tools)
  participant Runner as qnx_kit_run (QNX 8.0)

  Agent->>Hooks: Edit C/C++ source (H2 post_edit)
  Hooks-->>Agent: Run M3 R01–R09 RT lint (blocks/warns on malloc/MsgSend/mlockall)
  Agent->>MCP: qnx_build(project_dir, cflags, target)
  MCP-->>Agent: Structured -fdiagnostics-format=json + ELF build_id
  Agent->>Hooks: Invoke qnx_deploy_run / qnx_run_start (H4/H8)
  Hooks->>Hooks: Verify L0–L3 policy + single-use HMAC nonce (hw:*)
  Agent->>MCP: qnx_deploy_run(local_path, args=[...], timeout_s=30)
  MCP->>Runner: Content-addressed upload -> setpgid + dumper pulse + deadline
  Runner-->>MCP: JSON outcome (exited/crashed/timeout, group_clean=true, core_path)
  MCP->>MCP: qnx_get_crash -> verify core exe/PID/GNU build ID -> nto*-gdb MI2
  Agent->>MCP: qnx_rt_capture_kev -> qnx_rt_schedulability -> qnx_rt_report
  Agent->>Hooks: Complete task (H5 stop_gate + ledger receipt)
```

---

## 60-Second Quickstart

### 1. Install & Check Environment
```bash
git clone https://github.com/KhyatiNinad/qnx-agentic-kit.git
cd qnx-agentic-kit
pip install -e ".[mcp,dev]"

# Source QNX SDP 8.0 when available (optional for offline lint/bench/replay)
source ~/qnx800/qnxsdp-env.sh
python3 -m cli.qak doctor --brief
```

### 2. Wire All 7 AI Harnesses from One Command
```bash
# Preview configs for all 7 clients (claude, cursor, codex, copilot, antigravity, opencode, gemini-cli)
python3 -m cli.qak install --client all --host linux --dry-run

# Or install for a specific client (e.g., Windows + WSL2 Antigravity or Linux Claude Code)
python3 -m cli.qak install --client claude --host linux
python3 harnesses/_base/verify.py
```

### 3. Run the Full Offline Verification Suite (No QNX Target Required)
```bash
python3 -m unittest discover -s tests -v
python3 -m pytest -q
python3 bench/seeded_faults/w1/run_w1_recall.py --include-fixtures
python3 -m bench.report_matrix --condition C4
bash codelab/test.sh
```

---

## Verified Results (Observed in Repository Checks)

| Check | Scope | Observed Result |
|---|---|---|
| **Offline Unit & Contract Suite** | `python3 -m unittest discover -s tests -v` / `pytest` | **25/25 PASS** (MCP 53-tool schema/annotation audit, cooperative cancellation, `QAK_WORKSPACE` confinement, `check_build_args`, ELF build-ID & `core_mismatch` provenance, GDB/MI2 parser, `QAK_ALLOW_TARGETS`/`QAK_SSH_HOSTS`, 36+ `M7` rules, `H3`/`H4`/`H7`/`H8`, Zip Slip, HMAC single-use nonces) |
| **7-Harness Config Generator** | `python3 harnesses/_base/verify.py` | **7/7 PASS** (`claude`, `cursor`, `codex`, `copilot`, `antigravity`, `opencode`, `gemini-cli`) |
| **W1 Seeded-Fault RT Lint** | `python3 bench/seeded_faults/w1/run_w1_recall.py --include-fixtures` | **`precision=1.000, recall=1.000, f1=1.000`** (`tp=12, fp=0, fn=0`) |
| **`QNX-Bench` Matrix (Replay)** | `python3 -m bench.report_matrix --condition C4` | **30/30 tasks × 7/7 harnesses** (`pass@1=1.00, lint_clean=1.00, evidence=1.00, grade=C`) |
| **Live QNX 8.0 QEMU RT Probe** | `qnx_rt_probe` (`test-plan.md` L10) | **QNX 8.0 QEMU PASS** (`100 samples, p50=979.17us, p99=1345.08us, grade=C`) |

---

## Complete Capability Catalog

### 53 Hardened MCP Tools (`mcp/qnx_kit_server/server.py`)

Every tool declares `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint: false`), `outputSchema`, `structuredContent`, required-field validation, and `QakToolError` envelopes (`{ok: false, error: {code, message, hint, details}}`).

| Module | Count | Tools |
|---|---|---|
| **Core & Jobs** | 4 | `qnx_env_check`, `qnx_version`, `qnx_job_status`, `qnx_job_cancel` |
| **M1 Docs Grounding** | 5 | `qnx_docs_search`, `qnx_api_lookup`, `qnx_docs_fetch` (SSRF-hardened), `qnx_explain_error`, `qnx_utility_usage` |
| **M2 Scaffolds** | 2 | `qnx_scaffold_project` (`rt_loop`, `ipc_server`, `resmgr`, `ort_worker`, `decision_adapter`), `qnx_scaffold_resmgr` |
| **M3 RT Static Lint** | 2 | `qnx_rt_lint` (`R01`–`R09` + `// rt-suppress:R03`), `qnx_rt_lint_explain` |
| **M4 Target, Build, Run, Crash & File/Proc Ops** | 16 | `qnx_target_up`, `qnx_target_down`, `qnx_target_status`, `qnx_target_register`, `qnx_target_unregister`, `qnx_build` (JSON diagnostics + ELF build ID + `check_build_args`), `qnx_deploy_run` (content-addressed + `qnx_kit_run` + `remote_binary` + `run_as`), `qnx_run_start`, `qnx_run_poll`, `qnx_run_stop`, `qnx_get_crash` (dumper provenance + `nto*-gdb` MI2), `qnx_logs` (non-blocking `slog2info` JSON), `qnx_process_stop` (`/proc/<pid>/ctl` verified), `qnx_file_put`, `qnx_file_get`, `qnx_file_list` (`lstat`, no symlink follow) |
| **M5 Real-Time Evidence** | 7 | `qnx_rt_trace_ingest`, `qnx_rt_capture_kev` (`tracelogger`+`traceprinter`), `qnx_rt_analyze` (6 analyses), `qnx_rt_schedulability` (fixed-priority RTA), `qnx_rt_budget_check`, `qnx_rt_compare` (Mann-Whitney U + bootstrap CI), `qnx_rt_report` (SVG + HTML) |
| **M6 Introspection** | 3 | `qnx_pidin_parse` (live target query or text parse), `qnx_slay_check`, `qnx_hogs_top` (live target query or text parse) |
| **M7 Porting Audit** | 2 | `qnx_port_audit` (**36+ QNX 8.0 rules**: `epoll`, `eventfd`, `timerfd`, `signalfd`, `sched_setaffinity`, `SCHED_APS_*`, `io-pkt`→`io-sock`, `-lsocket`), `qnx_port_patch_check` |
| **M8 Image & Security** | 2 | `qnx_ifs_audit` (QNX `mkifs` `.build`), `qnx_secpol_check` (least-privilege `secpol`) |
| **M9 Inference & Decision** | 4 | `qnx_infer_benchmark`, `qnx_ort_worker_check`, `qnx_decision_probe` (`/v1/systemone` + SPDX manifest), `qnx_tokenizer_parity` |
| **M10 Sim Bridge** | 2 | `qnx_sim_bridge_status`, `qnx_sim_step` |
| **M11 Assurance & CI** | 2 | `qnx_assurance_case` (GSN claims), `qnx_ci_gate_eval` |
| **M12 Self-Audit** | 2 | `qnx_mcp_health`, `qnx_tool_audit` (handler + schema parity verification) |

### `qak` CLI Commands (`cli/qak/`, Zero-Dependency Python Stdlib)

| Command | Purpose |
|---|---|
| `qak doctor [--brief] [--json]` | Inspect QNX SDP 8.0 (`QNX_HOST`, `QNX_TARGET`), `qcc`, `mkqnximage`, QEMU, KVM, and `traceprinter` |
| `qak install --client <name\|all> --host <linux\|wsl\|mac\|windows>` | Render & install MCP configs, hooks, and skills for any of the 7 harnesses |
| `qak lint <paths...> [--changed] [--json]` | Run `R01`–`R09` real-time static checks locally or in CI |
| `qak approve issue --action <op>` | Mint single-use HMAC-SHA256 approval tokens for `L3` hardware actuation (`hw:*`) |
| `qak ledger [add\|status\|verify]` | Append & verify OS-locked SHA-256 hash-chained evidence in `~/.qnx_kit/ledger.jsonl` |
| `qak scrub <path>` | Redact credentials, tokens, and PII prior to sharing bundles |
| `qak bundle` / `qak replay <bundle>` | Package & verify offline evidence archives (Zip Slip traversal blocked) |
| `qak attest` | Emit PR/CI build & environment attestation JSON |

### 14 Canonical Skills (`skills/`) & 4 Specialist Agents (`agents/`)

- **Skills:** `qnx-getting-started`, `qnx-journey`, `qnx-realtime-design`, `qnx-ipc-and-resmgr`, `qnx-debugging`, `qnx-trace-analysis`, `qnx-porting`, `qnx-aports` (Alpine `APKBUILD` porting), `qnx-image-and-security`, `qnx-ml-inference`, `qnx-sim-bridge`, `qnx-assurance`, `qnx-ci-gates`, `qnx-codelab-writer`.
- **Agents:** `qnx-rt-reviewer`, `qnx-trace-analyst`, `qnx-porter`, `qnx-bench-verifier`.

---

## Security Model & Honest Scope

| Boundary | Enforcement |
|---|---|
| **Target Allowlist & Pinning** | `QAK_ALLOW_TARGETS` restricts target names; `QAK_SSH_HOSTS` + `host_key_fingerprint` (`SHA256:...`) pin SSH-only boards/AMIs (`StrictHostKeyChecking=yes`); link-local/metadata IPs (`169.254.0.0/16`, `fe80::/10`, `fc00::/7`) are refused. |
| **Workspace & Build Safety** | `QAK_WORKSPACE` confines host paths via `os.path.realpath()`; `check_build_args` blocks `-wrapper`, `-specs=`, `-fplugin=`, and `make -f`/`--eval`; `remote_binary` and `qnx_process_stop` block PID 1, critical procs, shells, and `/proc/boot`, `/bin`, `/sbin`, `/usr`, `/system`. |
| **Autonomy & Auditability** | `L0`–`L3` policy (`qak-policy.yaml`) + single-use HMAC-SHA256 `L3` tokens (`H8_autonomy_guard`); SHA-256 chained `ledger.jsonl`. |
| **Honest Limitations** | (1) `qnx_kit_run.c` requires a QNX SDP 8.0 build host to cross-compile for live targets (verified offline on host via structural/contract tests; live target execution requires QEMU/hardware + SDP). (2) `build` executes project `Makefile`/`CMakeLists.txt` scripts on the host — only build trusted trees. (3) Descendants calling `setsid()` can escape POSIX process groups. (4) `qnx_sim_step` (`M10`) is an offline deterministic plant model, not a physics simulator. |

---

## Project Layout & Docs

- **Implementation Plans:** [implementation-plan.md](implementation-plan.md) · [implementation-plan-new.md](implementation-plan-new.md) (v2 architecture & roadmap)
- **Test Plan & Bench:** [test-plan.md](test-plan.md) · `bench/tasks/T01`–`T30` · [installation-guide.md](installation-guide.md)
- **Hands-On Lab:** [codelab/codelab.md](codelab/codelab.md) · [codelab/test.sh](codelab/test.sh)
- **License:** Apache License, Version 2.0 ([LICENSE](LICENSE) · [NOTICE](NOTICE))
