# QNX Agentic Kit (`qak`) — Agentic Engineering Harness for QNX OS 8.0

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Target: QNX OS 8.0](https://img.shields.io/badge/Target-QNX%20OS%208.0-green.svg)](#prerequisites)

*7 AI Coding Harnesses · 8 Deterministic Policy Hooks · 53 Hardened MCP Tools · Target C Runner & GDB/MI2 Crash Provenance · `.kev` Kernel Trace & RTA Evidence · Cryptographic Governance Ledger · 14 Canonical Skills · 30-Task `QNX-Bench`*

<p align="center">
  <img src="docs/img/hero-four-layers.svg" alt="QNX Agentic Kit — One Kit, Four Layers" width="100%"/>
</p>

## What Is `qnx-agentic-kit`?

**`qnx-agentic-kit`** is a complete, harness-agnostic engineering kit for **QNX OS 8.0** teams who want AI coding agents to build, lint, deploy, debug, and profile real-time targets safely. With one `qak install` command, it wires **53 typed MCP tools**, **14 domain skills**, and **8 deterministic policy hooks (`H1`–`H8`)** into **7 AI harnesses** (`claude`, `codex`, `gemini-cli`, `antigravity`, `opencode`, `cursor`, and `copilot`) — replacing ad-hoc SSH shells with bounded, process-group-tracked runs that leave zero orphan processes. When a binary faults, `qnx_get_crash` matches `/proc/dumper` cores against the local ELF's GNU Build ID and PID before returning a GDB/MI2 source-level backtrace, refusing stale symbols (`core_mismatch`), while `.kev` trace tools report schedulability with explicit **Grade C (QEMU)** vs hardware timing provenance. You don't even need QNX SDP 8.0 installed to explore the kit: on any machine you can run `qak doctor` to inspect missing host tools and fix hints, validate all 7 harness configs, and run the **26 offline unit and security tests** (`python -m unittest discover -s tests -v` / `pytest -q`).

## Where Everything Runs (Deployment Topology)

<p align="center">
  <img src="docs/img/deployment-topology.svg" alt="QNX Agentic Kit — Deployment Topology (Developer Machine, QNX Host/WSL2, QNX 8.0 Target)" width="100%"/>
</p>

> **Hands-On Codelab:** Walk through installation, 7-harness wiring, RT lint, crash provenance, `.kev` RTA, and cryptographic governance in **[docs/codelab-qnx-agentic-kit.md](docs/codelab-qnx-agentic-kit.md)**.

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
| **1. Multi-Harness Adapter (`qak install`)** | One canonical source → native configs, skills & hooks for **7 harnesses** (`claude`, `cursor`, `codex`, `copilot`, `antigravity`, `opencode`, `gemini-cli`) | Every engineer on a team gets identical QNX guardrails regardless of AI IDE/CLI (`7/7` verified by `harnesses/_base/verify.py`). |
| **2. Edit-Loop Safety Hooks (`H1`–`H8`)** | Session doctor (`H1`), post-edit RT lint (`H2`), pre-shell injection & `git add $QNX_TARGET` guard (`H3`), MCP guard (`H4`), stop-gate (`H5`), RT reminder (`H6`), secret redactor (`H7`), `L0`–`L3` autonomy & HMAC guard (`H8`) | Stops RT regressions and unsafe target commands *before* code ever compiles or touches hardware. |
| **3. Static RT & Porting Analyzers** | **9 RT Lint Rules (`R01`–`R09`)** (`F1=1.000` on seeded faults), **36+ Linux-to-QNX 8.0 Porting Rules (`PORT-001`..`036`)**, plus **IFS `.build` & `secpol` Audits** | Catches QNX microkernel determinism bugs, `io-pkt` → `io-sock` / APS migrations, and overly permissive IFS images offline. |
| **4. Zero-Orphan Target Runner & Crash Provenance** | Target C helper (`qnx_kit_run.c`), `DCMD_DUMPER_NOTIFYEVENT`/`GETPATH`, GNU build-ID & PID provenance, `ntox86_64-gdb`/`ntoaarch64-gdb` MI2 backtraces, `/proc/<pid>/ctl` verified `qnx_process_stop`, `O_NOFOLLOW` file ops, QEMU + SSH-only AMI/board + Serial drivers | No raw target shell needed; timeouts leave zero orphans; stale/rebuilt cores are refused (`core_mismatch`); running binaries never hit `ETXTBSY`. |
| **5. Real-Time Kernel Trace & RTA Evidence** | Live `.kev` capture (`tracelogger` + `traceprinter`), `qnx_rt_probe.c`, **6 trace analyses**, fixed-priority **RTA schedulability**, YAML budget checks, **Mann-Whitney U + bootstrap CI** regression comparison, SVG/HTML reports, **Grade A/B/C** tagging | Replaces "it felt fast" with statistical timing proof and honest hardware-vs-QEMU caveats. |
| **6. Cryptographic Governance (`qak` CLI)** | Single-use **HMAC-SHA256 `L3` approval nonces** (`qak approve`), OS-locked **SHA-256 hash-chained `ledger.jsonl`** (`qak ledger verify`), credential scrubber (`qak scrub`), Zip-Slip-safe **offline bundles** (`qak bundle`/`replay`), and PR attestation (`qak attest`) | Every AI-assisted build, lint pass, and trace check is cryptographically linked and replayable offline. |
| **7. Knowledge, Scaffolding, Bench & Codelab** | **5 grounded doc tools**, **5 project scaffolds**, **4 AI/decision tools**, **14 canonical skills** (incl. `qnx-aports`), **4 specialist agents**, **30-task `QNX-Bench`**, and **Step-by-Step Codelab** | Ready for day-one onboarding, Linux-to-QNX porting, and deterministic ONNX/decision workloads. |

---

## Architecture

![QNX Agentic Dev Kit Architecture](docs/img/kit-architecture.svg)

### Closed-Loop Verification & Crash Provenance Flow

![Closed-Loop QNX Verification & Crash Provenance](docs/img/verification-loop.svg)

---

## Hierarchical Skills, Hooks, Commands & Agents (Multi-Harness Layer)

Instead of shipping loose Markdown prompts, `qnx-agentic-kit` compiles **14 canonical skills**, **8 deterministic Python stdlib hooks (`H1`–`H8`)**, **8 slash commands**, and **4 specialist subagents** into native configs for all **7 AI coding harnesses** via `qak install`.

![Skills, Hooks, Commands & Agents Hierarchy](docs/img/skills-hooks-hierarchy.svg)

```mermaid
flowchart TD
  SHROOT["Canonical Harness Layer · Rendered to 7 Clients via qak install"]

  SHROOT --> HK["1. Lifecycle Policy Hooks (H1–H8)"]
  SHROOT --> SK1["2. Core & RT Skills (7)"]
  SHROOT --> SK2["3. Porting, Security & AI Skills (7)"]
  SHROOT --> CA["4. Commands (8) & Specialist Agents (4)"]

  HK --> HK1["Session & Prompt: H1_session_start · H6_rt_reminder"]
  HK --> HK2["Edit & Shell: H2_post_edit (R01–R09) · H3_pre_shell"]
  HK --> HK3["MCP, Secrets & Autonomy: H4_mcp_guard · H7_secret_guard · H8_autonomy_guard (HMAC L3)"]
  HK --> HK4["Completion Gate: H5_stop_gate (ledger + budget receipt)"]

  SK1 --> S1["Onboarding: qnx-getting-started · qnx-journey · qnx-codelab-writer"]
  SK1 --> S2["RT & IPC: qnx-realtime-design · qnx-ipc-and-resmgr"]
  SK1 --> S3["Debug & Trace: qnx-debugging · qnx-trace-analysis"]

  SK2 --> S4["Porting: qnx-porting · qnx-aports"]
  SK2 --> S5["Image, AI & Sim: qnx-image-and-security · qnx-ml-inference · qnx-sim-bridge"]
  SK2 --> S6["Assurance & CI: qnx-assurance · qnx-ci-gates"]

  CA --> CMD["Slash Commands: /qnx-doctor · /qnx-build · /qnx-lint · /qnx-port · /qnx-trace · /qnx-rta · /qnx-gate · /qnx-bench"]
  CA --> AGT["Subagents: qnx-rt-reviewer · qnx-trace-analyst · qnx-porter · qnx-bench-verifier"]
```

### Policy Hooks (`H1`–`H8` · `hooks/policy/`)

| Hook | Trigger Event | Enforcement & Guardrail |
|---|---|---|
| `H1_session_start` | Session start | Runs `qak doctor` and loads `qak-policy.yaml` autonomy level (`L0`–`L3`). |
| `H2_post_edit` | After file edit | Runs `R01`–`R09` RT static lint on modified C/C++ files before build. |
| `H3_pre_shell` | Before shell command | Blocks `sudo rm -rf /`, nested `sh -c` attacks, `git add $QNX_TARGET`, unapproved `mkqnximage`, and unapproved `ssh`/`scp` writes (while allowing read-only `scp` pulls). |
| `H4_mcp_guard` | Before MCP tool call | Validates required arguments for `qnx_build`, `qnx_target_up`, and `qnx_deploy_run`, and gates `hw:*` target deploys on `L3` approval tokens. |
| `H5_stop_gate` | Task completion | Verifies fresh lint and timing-budget receipts exist in `~/.qnx_kit/ledger.jsonl` before allowing completion. |
| `H6_rt_reminder` | Prompt submit | Detects real-time/deadline keywords and injects RT & evidence discipline reminders. |
| `H7_secret_guard` | Pre-tool / I/O | Recursively scans nested dicts/args for API keys, PEM blocks, and URL credentials. |
| `H8_autonomy_guard` | Pre-actuation | Enforces `L0`–`L3` policy from disk (cannot be spoofed by caller payload) and verifies single-use HMAC-SHA256 nonces (`qak approve`). |

### 14 Canonical Skills (`skills/`), 8 Commands (`commands/`) & 4 Agents (`agents/`)

| Category | Names | Purpose |
|---|---|---|
| **Core & Real-Time Skills (7)** | `qnx-getting-started`, `qnx-journey`, `qnx-realtime-design`, `qnx-ipc-and-resmgr`, `qnx-debugging`, `qnx-trace-analysis`, `qnx-codelab-writer` | SDP bootstrap, deterministic FIFO/priority-inheritance design, `MsgSend`/`MsgReply` & resource managers, dumper/GDB/MI2 crash triage, `.kev` RTA, and codelab authoring. |
| **Porting, Security & AI Skills (7)** | `qnx-porting`, `qnx-aports`, `qnx-image-and-security`, `qnx-ml-inference`, `qnx-sim-bridge`, `qnx-assurance`, `qnx-ci-gates` | Linux→QNX 8.0 porting & Alpine `APKBUILD` packaging, `mkifs`/`secpol` hardening, ONNX Runtime & `llama.cpp` jitter bounds, step-lock sim, GSN assurance, and CI tollgates. |
| **Slash Commands (8)** | `/qnx-doctor`, `/qnx-build`, `/qnx-lint`, `/qnx-port`, `/qnx-trace`, `/qnx-rta`, `/qnx-gate`, `/qnx-bench` | Instant one-shot workflows inside supported IDE/CLI chats. |
| **Specialist Agents (4)** | `qnx-rt-reviewer`, `qnx-trace-analyst`, `qnx-porter`, `qnx-bench-verifier` | Role-scoped subagent prompts for RT code review, trace analysis, Linux-to-QNX porting, and benchmark verification. |

---

## Hierarchical MCP Tool Architecture (53 Hardened Tools)

Every MCP tool in `qnx-kit` declares `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint: false`), `outputSchema`, `structuredContent`, strict required-field schema validation, cooperative `notifications/cancelled` process termination, and `QakToolError` envelopes (`{ok: false, error: {code, message, hint, details}}`).

![53 MCP Tools Hierarchy](docs/img/mcp-hierarchy.svg)

```mermaid
flowchart TD
  ROOT["qnx-kit MCP Server (53 Typed Tools · 4 Domains · 14 Groups)"]

  ROOT --> D1["1. Target Runtime, Build & Crash (16)"]
  ROOT --> D2["2. RT Safety, Evidence & Introspection (12)"]
  ROOT --> D3["3. Docs, Scaffolding, Porting & Security (11)"]
  ROOT --> D4["4. AI Inference, Sim, Assurance & Quality (14)"]

  D1 --> G1A["Target Lifecycle & Pinning (5)<br/>qnx_target_up · qnx_target_down · qnx_target_status<br/>qnx_target_register · qnx_target_unregister"]
  D1 --> G1B["Build & Bounded Execution (5)<br/>qnx_build · qnx_deploy_run<br/>qnx_run_start · qnx_run_poll · qnx_run_stop"]
  D1 --> G1C["Crash Provenance, Logs & Control (3)<br/>qnx_get_crash · qnx_logs · qnx_process_stop"]
  D1 --> G1D["Symlink-Safe File Ops (3)<br/>qnx_file_put · qnx_file_get · qnx_file_list"]

  D2 --> G2A["RT Static Lint (2)<br/>qnx_rt_lint · qnx_rt_lint_explain"]
  D2 --> G2B[".kev Trace & RTA Evidence (7)<br/>qnx_rt_capture_kev · qnx_rt_trace_ingest · qnx_rt_analyze<br/>qnx_rt_schedulability · qnx_rt_budget_check · qnx_rt_compare · qnx_rt_report"]
  D2 --> G2C["Live & Offline Introspection (3)<br/>qnx_pidin_parse · qnx_slay_check · qnx_hogs_top"]

  D3 --> G3A["Grounded QNX 8.0 Docs (5)<br/>qnx_docs_search · qnx_api_lookup · qnx_docs_fetch<br/>qnx_explain_error · qnx_utility_usage"]
  D3 --> G3B["Deterministic Scaffolds (2)<br/>qnx_scaffold_project · qnx_scaffold_resmgr"]
  D3 --> G3C["Linux→QNX 8 Porting (2)<br/>qnx_port_audit · qnx_port_patch_check"]
  D3 --> G3D["IFS Image & Secpol (2)<br/>qnx_ifs_audit · qnx_secpol_check"]

  D4 --> G4A["Deterministic AI & Decision (4)<br/>qnx_infer_benchmark · qnx_ort_worker_check<br/>qnx_decision_probe · qnx_tokenizer_parity"]
  D4 --> G4B["Simulation Bridge (2)<br/>qnx_sim_bridge_status · qnx_sim_step"]
  D4 --> G4C["Assurance & CI Gate (2)<br/>qnx_assurance_case · qnx_ci_gate_eval"]
  D4 --> G4D["Core, Jobs & Self-Audit (6)<br/>qnx_env_check · qnx_version · qnx_job_status<br/>qnx_job_cancel · qnx_mcp_health · qnx_tool_audit"]
```

---

### Complete Tool-by-Tool Reference (All 53 Tools)

#### Domain 1 · Target Runtime, Build & Crash (16 Tools)

| Subgroup | Tool | What It Does & QNX 8.0 Mechanism |
|---|---|---|
| **Lifecycle & Pinning (5)** | `qnx_target_up` | Boots or connects to a QNX 8.0 target (`qemu`, `serial`, or `replay`), invoking `mkqnximage` when needed. |
| | `qnx_target_down` | Cleanly terminates the managed target job. |
| | `qnx_target_status` | Probes target liveness, architecture, `/proc/dumper` presence, `uname`, and lists registered targets. |
| | `qnx_target_register` | Registers an existing QNX 8.0 SSH-only target (Raspberry Pi 5, AWS Graviton AMI) gated by `QAK_SSH_HOSTS` and `SHA256:` host-key fingerprint pinning (`StrictHostKeyChecking=yes`). |
| | `qnx_target_unregister` | Removes a registered target and local key pin without touching the remote hardware. |
| **Build & Bounded Run (5)** | `qnx_build` | Auto-sources `qnxsdp-env.sh`, enforces `check_build_args`, compiles C/C++ (`qcc`/`CMake`/`Make`), Rust, or Python, parses `-fdiagnostics-format=json`, and inspects ELF `ldqnx` & GNU `build_id`. |
| | `qnx_deploy_run` | Snapshots binary, uploads content-addressed `/tmp/qnx_kit/apps/<sha256_16>/` (no `ETXTBSY`), executes via `qnx_kit_run` with `setpgid`, POSIX timer deadline, stdin-EOF kill, optional `QAK_RUN_AS` drop, or `remote_binary` policy check. |
| | `qnx_run_start` | Launches a bounded background service via `qnx_kit_run -B` with an `fcntl`-locked PID file and control FIFO (`dir/ctl`). |
| | `qnx_run_poll` | Streams incremental `stdout`/`stderr` from byte offsets (`stdout_next`, `stderr_next`) without re-reading prior output. |
| | `qnx_run_stop` | Requests clean termination through the owning runner's control FIFO (`qnx_kit_run -K`). |
| **Crash, Logs & Control (3)** | `qnx_get_crash` | Captures dumper path (`DCMD_DUMPER_NOTIFYEVENT`/`GETPATH`), verifies core SHA-256, exe path, PID & GNU build ID (`core_mismatch` refusal on stale/rebuilt binaries), and extracts `ntox86_64-gdb`/`ntoaarch64-gdb` MI2 backtrace, locals, `$_siginfo`, and 64 thread stacks. |
| | `qnx_logs` | Runs non-blocking `slog2info -f -s -t` and returns structured JSON entries filtered by `process`, `min_severity`, `since_s`, `contains`, and `limit`. |
| | `qnx_process_stop` | Stops a user process verified by `/proc/<pid>/ctl` (`DCMD_PROC_INFO` creation `start_time` token + `/proc/<pid>/exefile`), refusing PID 1, `procnto*`, critical processes, and system dirs before sending `DCMD_PROC_SIGNAL`. |
| **Symlink-Safe File Ops (3)** | `qnx_file_put` | Uploads a file from `QAK_WORKSPACE` into `/tmp` or `/data` (never `/tmp/qnx_kit`) using `O_NOFOLLOW` directory traversal and SHA-256 verification. |
| | `qnx_file_get` | Downloads a remote file with size cap and SHA-256 verification into `QAK_WORKSPACE`. |
| | `qnx_file_list` | Read-only directory listing via `lstat` (`max_entries <= 1000`, `30s` alarm guard, never follows symlinks). |

#### Domain 2 · Real-Time Safety, Evidence & Introspection (12 Tools)

| Subgroup | Tool | What It Does & QNX 8.0 Mechanism |
|---|---|---|
| **RT Static Lint (2)** | `qnx_rt_lint` | Scans C/C++ for deterministic RT violations `R01`–`R09` (channel fixed priority, `PTHREAD_PRIO_NONE`, `malloc` in loop, unbounded `MsgSend`, non-periodic `sleep`, unchecked kernel returns, missing `SCHED_FIFO`, missing `mlockall`, hot-path `stdio`) with `// rt-suppress:R03` support. |
| | `qnx_rt_lint_explain` | Returns rule rationale, bad vs. good QNX code examples, fix steps, and doc references. |
| **`.kev` & RTA Evidence (7)** | `qnx_rt_capture_kev` | Captures live QNX kernel trace via `tracelogger` + `traceprinter` (or ingests traceprinter text) and summarizes tasks with Grade A/B/C tagging. |
| | `qnx_rt_trace_ingest` | Parses `traceprinter` text, CSV, or JSON event logs into per-task latency/WCET/jitter profiles. |
| | `qnx_rt_analyze` | Runs 6 targeted analyses: `latency_distribution`, `jitter_bounds`, `deadline_misses`, `priority_inversions`, `cpu_utilization`, `ipc_blocking`. |
| | `qnx_rt_schedulability` | Computes fixed-priority Response Time Analysis (RTA) across task sets or ingested `.kev` traces. |
| | `qnx_rt_budget_check` | Validates observed task profiles against `qak-budgets.yaml` deadlines and `max_p99_us` limits. |
| | `qnx_rt_compare` | Performs non-parametric Mann-Whitney U + bootstrap CI regression testing between baseline and candidate runs. |
| | `qnx_rt_report` | Generates standalone HTML reports with embedded SVG latency histograms, RTA tables, and `TIMING_CAVEAT` badges. |
| **Introspection (3)** | `qnx_pidin_parse` | Queries a live target (`pidin -F ...`) or parses pasted `pidin` output into structured thread states (`SEND`, `RECEIVE`, `REPLY`, `MUTEX`, `SCHED_OTHER` warnings). |
| | `qnx_slay_check` | Pre-flight safety evaluator checking protected QNX system processes and `MsgSend`-blocked client impact before `slay`. |
| | `qnx_hogs_top` | Queries a live target (`hogs -n 1`) or parses `hogs` output to rank top CPU consumers and flag threshold breaches. |

#### Domain 3 · Knowledge, Scaffolds, Porting & Security (11 Tools)

| Subgroup | Tool | What It Does & QNX 8.0 Mechanism |
|---|---|---|
| **Docs Grounding (5)** | `qnx_docs_search` | Searches indexed QNX 8.0 documentation titles and excerpts to prevent API guessing. |
| | `qnx_api_lookup` | Returns exact QNX 8.0 header, signature, thread/async safety, and documentation URL for kernel/POSIX symbols. |
| | `qnx_docs_fetch` | Fetches and trims official `qnx.com` doc pages with strict SSRF protection (blocks `file://`, subdomain spoofing). |
| | `qnx_explain_error` | Decodes QNX `errno`, signals, and `slog2` lines into QNX-specific root causes and remediation steps. |
| | `qnx_utility_usage` | Surfaces QNX target utility flags (`use <name>` or doc fallback) for `pidin`, `tracelogger`, `io-sock`, etc. |
| **Scaffolds (2)** | `qnx_scaffold_project` | Generates deterministic C/C++ project skeletons (`rt_loop`, `ipc_server`, `resmgr`, `ort_worker`, `decision_adapter`) with `CMakeLists.txt` and `qak-budgets.yaml`. |
| | `qnx_scaffold_resmgr` | Generates a QNX 8.0 `iofunc`/`dispatch_create`/`resmgr_attach` resource manager skeleton for `/dev/...`. |
| **Porting Audit (2)** | `qnx_port_audit` | Audits C/C++/CMake against **36+ Linux-to-QNX 8.0 rules** (`epoll`, `eventfd`, `timerfd`, `signalfd`, `sched_setaffinity`, `memfd_create`, `SCHED_APS_*` removed in 8.0, `io-pkt` → `io-sock`, `-lsocket`). |
| | `qnx_port_patch_check` | Verifies unified diffs for QNX portability regressions, `system()`/`popen()` introduction, and hardcoded Linux host paths. |
| **Image & Secpol (2)** | `qnx_ifs_audit` | Audits QNX `mkifs` `.build` files for exposed debug daemons (`qconn`, `telnetd`, `pdebug`), `777`/`666` permissions, `procnto`, `[+script]`, and `secpol`. |
| | `qnx_secpol_check` | Audits QNX security policy (`secpol`) rules for wildcard `allow *`, `procmgr_ability ALL`, or overly broad `untrusted`/`setuid` grants. |

#### Domain 4 · AI Inference, Simulation, Assurance & Server Quality (14 Tools)

| Subgroup | Tool | What It Does & QNX 8.0 Mechanism |
|---|---|---|
| **AI & Decision (4)** | `qnx_infer_benchmark` | Computes `min`/`max`/`mean`/`p50`/`p95`/`p99`/`std` inference latencies (µs) and budget pass/fail. |
| | `qnx_ort_worker_check` | Validates ONNX Runtime `.onnx` model path and deterministic single-thread/preallocated-arena RT worker contract. |
| | `qnx_decision_probe` | Probes `/v1/systemone` or `/v1/decisions` HTTP endpoints (CRLF-hardened) and enforces SPDX license rules on `decision_manifest.yaml`. |
| | `qnx_tokenizer_parity` | Inspects HuggingFace `tokenizer.json` (`BPE`/`Unigram`/`WordPiece`) vocab and special token IDs for C++/Python parity. |
| **Sim Bridge (2)** | `qnx_sim_bridge_status` | Reports deterministic step-lock simulation plant state and Grade C caveat. |
| | `qnx_sim_step` | Advances the offline deterministic plant model by `dt_ms` and returns position/velocity/risk telemetry. |
| **Assurance & CI (2)** | `qnx_assurance_case` | Assembles and scores structured GSN claims (`G1`–`G5`) across lint, RTA, tests, timing grade, and porting hygiene. |
| | `qnx_ci_gate_eval` | Evaluates release/CI tollgates (blocks production release if critical lint > 0, RTA fails, or timing is Grade C when hardware grade required). |
| **Core, Jobs & Audit (6)** | `qnx_env_check` / `qnx_version` | Host SDP/compiler/QEMU/KVM diagnostics (`run_doctor`) and server version/tool count metadata. |
| | `qnx_job_status` / `qnx_job_cancel` | Inspects stdout/stderr log tails and cancels background host jobs (such as QEMU instances). |
| | `qnx_mcp_health` / `qnx_tool_audit` | Verifies all subsystems import cleanly and audits 1-to-1 parity between `AVAILABLE_TOOLS`, `_TOOL_HANDLERS`, and Python signatures. |

---

## 60-Second Quickstart

- **QNX Version:** QNX OS 8.0 / QNX SDP 8.0.0 (`qnx800`)
- **Target:** QEMU `x86_64` with KVM (`QSTI` image: `output/ifs.bin` + `output/disk-qemu.vmdk`, 6 vCPUs, 8 GB RAM, SSH on `127.0.0.1:2222` as `qnxuser`), booted via `run-qsti-8g-fast.sh` (also supports `aarch64le`, SSH-only boards/AMIs, and serial targets)
- **Toolchain:** QNX SDP 8.0 `qcc` / `q++` (`gcc_ntox86_64` / `gcc_ntoaarch64le`) and Python 3.10+ stdlib `qak` CLI / MCP server on WSL2 Ubuntu 24.04

For full step-by-step instructions on installing WSL2, QNX SDP 8.0, QEMU/KVM, unpacking and booting the QSTI image with `run-qsti-8g-fast.sh`, configuring passwordless SSH, and installing `onnxruntime` APKs, see the **[QNX OS 8.0 Environment Setup Guide](docs/qnx-environment-setup.md)**.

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

# Or install for a specific client (use --host wsl on Windows + WSL2)
python3 -m cli.qak install --client antigravity --host wsl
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
| **Offline Unit & Contract Suite** | `python3 -m unittest discover -s tests -v` / `pytest` | **26/26 PASS** (53-tool schema/annotation audit, live Claude/Codex/Cursor hook envelope protocol & 7-adapter config schemas, cooperative cancellation, `QAK_WORKSPACE` confinement, `check_build_args`, ELF build-ID & `core_mismatch` provenance, GDB/MI2 parser, `QAK_ALLOW_TARGETS`/`QAK_SSH_HOSTS`, 36+ porting rules, `H3`/`H4`/`H7`/`H8`, Zip Slip, HMAC single-use nonces) |
| **7-Harness Config Generator** | `python3 harnesses/_base/verify.py` | **7/7 PASS** (`claude`, `cursor`, `codex`, `copilot`, `antigravity`, `opencode`, `gemini-cli`) |
| **Seeded-Fault RT Lint** | `python3 bench/seeded_faults/w1/run_w1_recall.py --include-fixtures` | **`precision=1.000, recall=1.000, f1=1.000`** (`tp=12, fp=0, fn=0`) |
| **`QNX-Bench` Matrix (Replay)** | `python3 -m bench.report_matrix --condition C4` | **30/30 tasks × 7/7 harnesses** (`pass@1=1.00, lint_clean=1.00, evidence=1.00, grade=C`) |
| **Live QNX 8.0 QEMU RT Probe** | `qnx_rt_probe` on QEMU x86_64 | **QNX 8.0 QEMU PASS** (`100 samples, p50=979.17us, p99=1345.08us, grade=C`) |

### Multi-Harness Testing Status (Windows 11 + WSL2 Ubuntu 24.04 + QNX 8.0 QSTI QEMU)

| # | Harness | Generated Configs (`--host wsl`) | Verification Status | Notes |
|---|---|---|---|---|
| 1 | `antigravity` | `.agents/plugins/qnx-agentic-kit/{plugin.json,mcp_config.json,hooks.json,skills/,agents/,rules/}` | **Live IDE PASS** | Verified in Antigravity IDE; `verify.py` PASS |
| 2 | `codex` | `.codex/config.toml`, `.codex/hooks.json` | **Live CLI + Desktop PASS** | `codex-cli 0.178.0-alpha.5` & Codex Desktop: `SessionStart`, `UserPromptSubmit` (`H6`), `Stop` hooks + live `qnx_env_check` (`PASS`) and `qnx_rt_lint` (`R03`) via WSL2 MCP (`startup_timeout_sec = 30`) |
| 3 | `cursor` | `.cursor/mcp.json`, `.cursor/hooks.json` | **Live IDE PASS** | `Cursor 3.34.23` (Grok Build): `.cursor/hooks.json` (`beforeMCPExecution`, `beforeSubmitPrompt`, `permission: deny` + exit `2`) & MCP verified in Cursor UI |
| 4 | `copilot` | `.vscode/mcp.json`, `.github/hooks/hooks.json` | **Live VS Code PASS** | `VS Code 1.150.0` (`github.copilot-chat 0.78.0`): `.vscode/mcp.json` (`servers.qnx-kit`) & `.github/hooks/hooks.json` verified in VS Code UI |
| 5 | `claude` | `.mcp.json`, `.claude/settings.json` | **Config + Hooks Verified** | `claude.exe 2.1.346` detects `.mcp.json`; `H1`/`H2`/`H3`/`H6` hook commands pass native envelope checks; MSIX `claude_desktop_config.json` wired (`claude auth login` needed only for headless `claude -p`) |
| 6 | `gemini-cli` | `.gemini/settings.json` | **MCP Connected (Auth Pending for `-p`)** | `@google/gemini-cli 0.73.0`: `gemini.cmd mcp list` reports `✓ qnx-kit ... Connected` via WSL2; requires interactive browser OAuth (`gemini.cmd`) or `GEMINI_API_KEY` for live `-p` prompts |
| 7 | `opencode` | `opencode.json`, `.opencode/skills/*/SKILL.md` | **MCP + 14 Skills Connected** | `opencode-ai 1.19.6`: `opencode.cmd mcp list` reports `✓ qnx-kit connected`; `opencode.cmd debug skill` loads all 14 `qnx-*` skills (use `opencode.cmd providers login` for fast cloud `opencode run`) |

Full verification details are recorded in [HARNESS_VERIFICATION_REPORT.md](HARNESS_VERIFICATION_REPORT.md).

---

## `qak` CLI Reference (`cli/qak/`, Zero-Dependency Python Stdlib)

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

---

## Security Model & Honest Scope

| Boundary | Enforcement |
|---|---|
| **Target Allowlist & Pinning** | `QAK_ALLOW_TARGETS` restricts target names; `QAK_SSH_HOSTS` + `host_key_fingerprint` (`SHA256:...`) pin SSH-only boards/AMIs (`StrictHostKeyChecking=yes`); link-local/metadata IPs (`169.254.0.0/16`, `fe80::/10`, `fc00::/7`) are refused. |
| **Workspace & Build Safety** | `QAK_WORKSPACE` confines host paths via `os.path.realpath()`; `check_build_args` blocks `-wrapper`, `-specs=`, `-fplugin=`, and `make -f`/`--eval`; `remote_binary` and `qnx_process_stop` block PID 1, critical procs, shells, and `/proc/boot`, `/bin`, `/sbin`, `/usr`, `/system`. |
| **Autonomy & Auditability** | `L0`–`L3` policy (`qak-policy.yaml`) + single-use HMAC-SHA256 `L3` tokens (`H8_autonomy_guard`); SHA-256 chained `ledger.jsonl`. |
| **Honest Limitations** | (1) `qnx_kit_run.c` requires a QNX SDP 8.0 build host to cross-compile for live targets (verified offline on host via structural/contract tests; live target execution requires QEMU/hardware + SDP). (2) `build` executes project `Makefile`/`CMakeLists.txt` scripts on the host — only build trusted trees. (3) Descendants calling `setsid()` can escape POSIX process groups. (4) `qnx_sim_step` is an offline deterministic plant model, not a physics simulator. |

---

## Documentation & Codelabs

- **Full Step-by-Step Codelab:** [docs/codelab-qnx-agentic-kit.md](docs/codelab-qnx-agentic-kit.md) *(install → 7-harness wiring → RT lint → build/deploy → crash provenance → `.kev`/RTA → HMAC & ledger)*
- **20-Minute Offline Smoke Lab:** [codelab/codelab.md](codelab/codelab.md) · [codelab/test.sh](codelab/test.sh)
- **License:** Apache License, Version 2.0 ([LICENSE](LICENSE) · [NOTICE](NOTICE))

---

> **Trademark Notice:** `"QNX"` is a descriptive term only. This project is not affiliated with, sponsored by, or endorsed by BlackBerry Limited or QNX Software Systems.  
> **Timing Honesty (`Grade A/B/C`):** QEMU/TCG measurements carry `TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade`.
