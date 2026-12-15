id: qnx-agentic-dev-kit
title: Build, Guard, and Verify QNX 8.0 Real-Time Systems with QNX Agentic Kit
summary: Install qnx-agentic-kit across 7 AI coding harnesses, enforce real-time lint hooks (R01-R09), build and run safely on QNX OS 8.0 targets, debug crashes with verified core provenance, capture .kev RTA evidence, and seal receipts in a cryptographic ledger.
categories: Getting Started, Real-Time & Safety, AI & Tooling
tags: qnx8, mcp, agentic, real-time, codelab
platforms: QEMU x86_64, Raspberry Pi 5 (aarch64le), AWS Graviton AMI, Linux, WSL2
status: published
authors: QNX Harness Adapter Team
feedback_link: https://github.com/KhyatiNinad/qnx-agentic-kit/issues

# Build, Guard, and Verify QNX 8.0 Real-Time Systems with QNX Agentic Kit

> **Trademark Notice:** `"QNX"` is a descriptive term only. This project is not affiliated with, sponsored by, or endorsed by BlackBerry Limited or QNX Software Systems.

---

## 1. What You Will Build
Duration: 02:00

In this codelab, you will install and operate **`qnx-agentic-kit`** (`qak` CLI + `qnx-kit` 53-tool MCP server + `H1`–`H8` hooks + 14 Agent Skills) to turn **any** AI coding harness — Claude Code, Cursor, Codex CLI, GitHub Copilot, Antigravity, OpenCode, or Gemini CLI — into a disciplined **QNX Neutrino RTOS 8.0** engineering environment.

![QNX Agentic Kit — One Kit, Four Layers](img/hero-four-layers.svg)

![QNX Agentic Dev Kit Architecture](img/kit-architecture.svg)

**What you will do step by step:**
1. Install `qnx-agentic-kit` and run `qak doctor` to verify QNX SDP 8.0, `qcc`, QEMU/KVM, and `traceprinter`.
2. Wire all **7 AI coding harnesses** from one canonical source via `qak install` and verify zero drift.
3. Trigger and fix real-time safety violations (`R01`–`R09`) and Linux-to-QNX 8.0 porting issues (`M7` 36+ rules) **before code compiles**.
4. Scaffold a deterministic QNX C/C++ loop (`M2`), cross-compile with `qnx_build` (`-fdiagnostics-format=json` + ELF build ID), and deploy safely without `ETXTBSY` or orphan processes.
5. Debug a crashing QNX binary using **`qnx_get_crash`** (`dumper` pulse + GNU build-ID provenance + `ntox86_64-gdb` MI2) and observe `core_mismatch` refusal on stale cores.
6. Inspect live thread states (`pidin` `SEND`/`RECEIVE`/`REPLY`/`MUTEX`) and `slog2` logs, and stop a hung user-space process safely with `/proc/<pid>/ctl` verification.
7. Capture `.kev` kernel trace evidence, run fixed-priority Response Time Analysis (RTA) and Mann-Whitney U regression checks with **Grade A/B/C** timing caveats.
8. Issue single-use HMAC-SHA256 `L3` approval tokens, verify the SHA-256 hash-chained ledger, scrub secrets, and replay an offline evidence bundle.

![Closed-Loop QNX Verification & Crash Provenance](img/verification-loop.svg)

> aside positive
> **Two Ways to Complete This Lab:** Every step below supports **Track A (Live QNX 8.0 Target — QEMU/KVM, AWS Graviton AMI, or Raspberry Pi 5)** AND **Track B (Offline / CI Replay Mode — zero QNX SDP or QEMU required)** using `driver="replay"` and `qak` stdlib tooling.

---

## 2. Before You Begin
Duration: 04:00

### System Requirements

![QNX Agentic Kit Deployment Topology](img/deployment-topology.svg)

| Requirement | Track A: Live QNX 8.0 Target | Track B: Offline / CI Replay |
|---|---|---|
| **OS** | Ubuntu 22.04+ / WSL2 Linux x86_64 (or macOS/Windows client via `ssh -T` to Linux build host) | Linux, macOS, WSL2, or Windows |
| **Python** | Python **3.10+** (`python3 --version`) | Python **3.10+** |
| **QNX SDP 8.0** | Installed via QNX Software Center (`~/qnx800/qnxsdp-env.sh`) with free non-commercial license | Not required |
| **Target** | QEMU (`qemu-system-x86_64` + `/dev/kvm` + `libvirt` `virbr0`) OR SSH-reachable QNX 8.0 board/AMI (`aarch64le`) | Built-in `ReplayDriver` + 30-task `QNX-Bench` |
| **AI Client** | Any of: Claude Code, Cursor, Codex CLI, GitHub Copilot, Antigravity, OpenCode, Gemini CLI | Optional (CLI/Python checks work standalone) |

### Host Preparation (Live QEMU Track)

Follow our interactive **[QNX 8.0 Environment Setup Guide](qnx-environment-setup/index.html#0)** for Windows + WSL2 + nested KVM (`.wslconfig`) + QSTI QEMU (`127.0.0.1:2222`, user `qnxuser`, `~/.ssh/qnx-target`). For a bare Ubuntu host or `libvirt` `virbr0` setup:

1. Obtain a non-commercial QNX SDP 8.0 license following [Get a Free Non-Commercial QNX 8.0 License](https://qnx.github.io/codelabs/get-non-commercial-qnx-license/) and install into `~/qnx800`.
2. Install virtualization & OpenSSH packages and join the `kvm` group (plus optional `libvirt` if using `virbr0`):
   ```bash
   sudo apt-get update
   sudo apt-get install -y qemu-system-x86 bridge-utils python3-venv git openssh-client cmake
   sudo usermod -aG kvm "$USER"
   # Optional for mkqnximage --run / virbr0:
   # sudo apt-get install -y libvirt-daemon-system && sudo usermod -aG libvirt "$USER"
   # Log out and back in for group membership to take effect
   ```
3. Generate an ed25519 SSH key for QSTI QEMU (`~/.ssh/qnx-target` or `~/.ssh/id_ed25519`):
   ```bash
   [ -f ~/.ssh/qnx-target ] || ssh-keygen -t ed25519 -N '' -f ~/.ssh/qnx-target
   ```

> aside negative
> **Security Notice:** `qnx_build` executes a project's own `Makefile` or `CMakeLists.txt` on the build host. Only point `qnx-kit` at repositories you trust, confine host paths with `QAK_WORKSPACE`, and restrict target names with `QAK_ALLOW_TARGETS`.

---

## 3. Install `qnx-agentic-kit` & Run `qak doctor`
Duration: 04:00

Create an isolated workspace and Python virtual environment so everything in this codelab is clean and reproducible.

1. **Clone and install in editable mode (with MCP and test dependencies):**
   ```bash
   export QAK_LAB="$HOME/qak-codelab"
   mkdir -p "$QAK_LAB/work" && cd "$QAK_LAB"

   git clone https://github.com/KhyatiNinad/qnx-agentic-kit.git
   python3 -m venv "$QAK_LAB/venv"
   source "$QAK_LAB/venv/bin/activate"
   pip install -e "./qnx-agentic-kit[mcp,dev]"
   ```

2. **Configure security confinement boundaries:**
   ```bash
   export QAK_WORKSPACE="$QAK_LAB/work"
   export QAK_ALLOW_TARGETS="qemu*,dev*,cl*"
   export QAK_SSH_HOSTS="127.0.0.1,localhost"
   export QAK_TRUST_FIRST_USE=1
   export QAK_NONCE_SECRET="demo-secret-2026"
   export QAK_STATE_DIR="$QAK_LAB/state"
   export QAK_TARGETS_DIR="$QAK_LAB/targets"
   ```
   - `QAK_WORKSPACE`: Confines all host file/build paths via `os.path.realpath()` (prevents symlink escape).
   - `QAK_ALLOW_TARGETS`: Comma-separated globs of permitted target names.
   - `QAK_STATE_DIR` / `QAK_TARGETS_DIR`: Stores target images, pinned `known_hosts`, binary snapshots, and downloaded cores.

3. **Source QNX SDP 8.0 (Track A) and run `qak doctor`:**
   ```bash
   cd "$QAK_LAB/qnx-agentic-kit"
   # Track A (live SDP):
   [ -f ~/qnx800/qnxsdp-env.sh ] && source ~/qnx800/qnxsdp-env.sh

   python3 -m cli.qak doctor
   python3 -m cli.qak doctor --brief
   ```

**Checkpoint (Expected Output):**
- Track A prints `Overall Status: PASS`, showing `+ QNX_HOST`, `+ QNX_TARGET`, `[✓] qcc`, `[✓] mkqnximage`, `[✓] qemu-system-x86_64`, `[✓] traceprinter`, and KVM timing potential.
- Track B (without SDP sourced) prints `WARN | SDP: Not Sourced | qcc: Missing | KVM: None (Grade C timing)` and still lets you run all offline lint, porting, replay, RTA, and ledger workflows.

---

## 4. Wire All 7 AI Harnesses & Verify MCP Health
Duration: 04:00

Unlike single-client MCP servers or standalone skill folders, `qnx-agentic-kit` generates **client-native MCP configs, policy hooks (`H1`–`H8`), slash commands, and 14 canonical skills** for 7 harnesses from one source of truth.

1. **Preview installation across all 7 harnesses:**
   ```bash
   python3 -m cli.qak install --client all --host linux --dry-run
   ```
   On Windows with WSL2, pass `--host wsl` so MCP launchers wrap cleanly into WSL2.

2. **Install for your active harness** (example: Antigravity on Windows + WSL2, or Claude Code / Cursor / Codex on Linux):
   ```bash
   # Choose one or more: claude | cursor | codex | copilot | antigravity | opencode | gemini-cli
   # Windows + WSL2 (wraps MCP launchers through wsl.exe):
   python3 -m cli.qak install --client antigravity --host wsl
   # Native Linux:
   python3 -m cli.qak install --client claude --host linux
   ```
   For **Claude Code**, this writes:
   - `.claude/settings.json` — wires `H1_session_start` .. `H8_autonomy_guard` via WSL2/Windows-safe hook commands.
   - `.mcp.json` — registers the `qnx-kit` stdio MCP server (`qnx_kit_server.server`). (For Claude Desktop, use `qak config --client claude --output ...claude_desktop_config.json`.)

   <details>
   <summary>Remote Build Box Setup (Agent on macOS/Windows -> QNX SDP on Linux Host)</summary>

   If your editor runs on macOS or Windows and QNX SDP 8.0 + KVM live on a Linux build box (`buildbox`), add `qnx-kit` over `ssh -T`:

   ```bash
   claude mcp add -s project qnx-kit -- ssh -T buildbox env \
     "QAK_ALLOW_TARGETS='dev*'" \
     "QAK_WORKSPACE=/home/$USER/qak-codelab/work" \
     /home/$USER/qak-codelab/venv/bin/python -m mcp.qnx_kit_server.server
   ```
   </details>

3. **Verify zero adapter drift and audit all 53 MCP tools:**
   ```bash
   python3 harnesses/_base/verify.py
   python3 -c '
   from mcp.qnx_kit_server.modules.m12_server_quality import qnx_mcp_health, qnx_tool_audit
   print("HEALTH:", qnx_mcp_health())
   print("AUDIT:", qnx_tool_audit())
   '
   ```

**Checkpoint:**
- `harnesses/_base/verify.py` reports `"all_passed": true` across all 7 clients.
- `qnx_mcp_health()` reports `"registered_tools": 53, "status": "ok"`.
- `qnx_tool_audit()` reports `"missing_handlers": [], "orphan_handlers": [], "schema_issues": []`.

4. **Prompt your AI agent to confirm MCP connectivity:**
   ```text
   Run qnx_env_check and qnx_mcp_health, then summarize what QNX tools and safety hooks are active.
   ```

---

## 5. Enforce Real-Time Safety & Porting Hygiene (`R01`–`R09` & `M7`)
Duration: 05:00

Before compiling anything for QNX 8.0, `qnx-agentic-kit` guards the edit loop against real-time violations and non-portable Linux APIs.

### Exercise A: Catch Real-Time Violations with `M3` (`R01`–`R09`)

1. Create a deliberately flawed real-time control loop in `$QAK_LAB/work/bad_servo.c`:
   ```bash
   cat > "$QAK_LAB/work/bad_servo.c" <<'EOF'
   #include <pthread.h>
   #include <stdlib.h>
   #include <stdio.h>

   void *worker(void *arg) {
       while (1) {
           char *buf = malloc(128);   // R03: heap alloc in hot loop
           printf("tick\n");          // R09: stdio in hot path
           free(buf);
       }
       return NULL;
   }

   int main(void) {                   // R08: missing mlockall(MCL_CURRENT | MCL_FUTURE)
       pthread_t t;
       pthread_create(&t, NULL, worker, NULL); // R07: missing SCHED_FIFO attrs
       return 0;
   }
   EOF
   ```

2. Run `qak lint` from CLI (and verify the `W1` seeded-fault recall benchmark):
   ```bash
   python3 -m cli.qak lint "$QAK_LAB/work/bad_servo.c" --json
   python3 bench/seeded_faults/w1/run_w1_recall.py --include-fixtures
   ```

3. Simulate what `H2_post_edit` + `H3_pre_shell` do automatically inside your harness:
   ```bash
   echo "{\"command\": \"git add \$QNX_TARGET/usr/include\"}" | python3 hooks/policy/h3_pre_shell.py
   ```
   Notice `H3_pre_shell` returns `"decision": "block"` (exit code `1`), preventing accidental QNX SDK leakage into Git.

### Exercise B: Catch Linux-to-QNX 8.0 Porting Bugs (`M7` 36+ Rules)

Test `qnx_port_audit` against common LLM porting hallucinations (`<sys/epoll.h>`, `sched_setaffinity`, and QNX 7.x Adaptive Partitioning `SCHED_APS_*` which was removed in QNX 8.0):

```bash
python3 -c '
from mcp.qnx_kit_server.modules.m07_ports import qnx_port_audit
snippet = """
#include <sys/epoll.h>
void pin_cpu() { sched_setaffinity(0, 0, NULL); }
void aps_old() { SchedCtl(SCHED_APS_QUERY_PARMS, 0, 0); }
"""
print(qnx_port_audit(snippet))
'
```

**Checkpoint:**
- `bad_servo.c` triggers `R03`, `R07`, `R08`, `R09`.
- `run_w1_recall.py` outputs `precision=1.000 recall=1.000 f1=1.000`.
- `qnx_port_audit` flags `PORT-001` (`epoll.h` → `ionotify`/`poll`), `PORT-019` (`sched_setaffinity` → `ThreadCtl(_NTO_TCTL_RUNMASK, ...)`), and `PORT-034` (`SCHED_APS` removed in QNX OS 8.0).

---

## 6. Scaffold, Cross-Build & Run Safely on Target
Duration: 06:00

### Step 6.1: Scaffold a Deterministic QNX Project (`M2`)
Generate a QNX 8.0 `rt_loop` project (includes `mlockall`, `CLOCK_MONOTONIC` + `clock_nanosleep(TIMER_ABSTIME)`, `CMakeLists.txt`, and `qak-budgets.yaml`):

```bash
python3 -c '
from mcp.qnx_kit_server.modules.m02_scaffold import qnx_scaffold_project
res = qnx_scaffold_project("servo_demo", template="rt_loop", dry_run=False, output_dir="'"$QAK_LAB/work/servo_demo"'")
print(res)
'
```

### Step 6.2: Ground QNX APIs & Cross-Build (`M1` + `M4`)
Before editing, ask your agent (or invoke `qnx_api_lookup("clock_nanosleep")` and `qnx_build`):
- **Track A (Live SDP):** `qnx_build` auto-sources `qnxsdp-env.sh`, validates flags via `check_build_args`, passes `-fdiagnostics-format=json`, generates a QNX CMake toolchain if needed, and inspects built ELF headers for `ldqnx` and GNU `build_id`.
- **Break-build exercise:** Introduce a typo in `servo_demo/src/main.cpp` and run `qnx_build` to observe structured `diagnostics[]` (`file`, `line`, `column`, `severity`, `message`), then revert it.

### Step 6.3: Boot Target (QEMU, SSH Board/AMI, Serial, or Replay)

- **Local QEMU target:** Call `qnx_target_up(driver="qemu", arch="x86_64")` (or use your running QEMU VM on `:2222`).
- **Existing QNX 8.0 hardware (Raspberry Pi 5) or AWS Graviton AMI (`aarch64le`):**
  ```bash
  export QAK_SSH_HOSTS="192.168.1.*,*.compute.amazonaws.com"
  ```
  Then ask your agent to call `qnx_target_register(name="devboard", host="<ip>", arch="aarch64le", host_key_fingerprint="SHA256:...")`.
- **Offline CI / No QEMU:** Use `driver="replay"`.

### Step 6.4: Content-Addressed Deploy & Bounded Run (`qnx_kit_run`)
When you run `qnx_deploy_run(local_path=..., args=[...], timeout_s=10)`:
1. The host binary is snapshotted under `~/.qnx_kit/state/targets/<name>/runs/<run_id>/bin/`.
2. The binary is uploaded to a **content-addressed** path `/tmp/qnx_kit/apps/<sha256_16>/<name>` (preventing QNX's `scp: Resource busy` error when overwriting a running binary).
3. On target, `qnx_kit_run` runs the program in its own `setpgid` process group with a POSIX timer deadline, capped stdout/stderr, stdin on `/dev/null`, and `-S` disconnect cleanup — leaving **zero orphan processes** on timeout or cancellation.

> aside positive
> **Non-Root Execution:** Set `QAK_RUN_AS=1000:1000` on the MCP server to drop `qnx_deploy_run` and `qnx_run_start` child privileges to an unprivileged UID/GID (`setgroups`/`setgid`/`setuid` verified in `qnx_kit_run.c`) while the runner retains root only to collect dumper cores.

---

## 7. Debug Crashes with Core Provenance (`qnx_get_crash`) & Live `pidin`/`slog2`
Duration: 06:00

### Part A: Verified Crash Backtrace (`dumper` + GNU Build ID + GDB/MI2)

Create a small crashing program `$QAK_LAB/work/crash_demo.c`:

```c
#include <stdio.h>

struct sensor { int offset; };

static int read_cal(const struct sensor *s) {
    return s->offset; // NULL dereference when s == NULL
}

int main(void) {
    const struct sensor *ptr = NULL;
    printf("reading=%d\n", read_cal(ptr));
    return 0;
}
```

Compile with debug symbols (`-g` and GNU build ID, default on `qcc`), deploy with `qnx_deploy_run`, and inspect the crash:

1. `qnx_kit_run` registers a QNX pulse (`MsgRegisterEvent` + `DCMD_DUMPER_NOTIFYEVENT` on `/proc/dumper`) before `fork()`, receives the PID pulse, queries `DCMD_DUMPER_GETPATH`, and moves the core into the run directory.
2. Calling `qnx_get_crash(target="qemu", run_id="<run_id>")` downloads the core (with size + SHA-256 verification), validates **executable path + PID + GNU build ID**, and drives `ntox86_64-gdb --interpreter=mi2` to return:
   - `signal_name`: `"SIGSEGV"`, `si_code_name`: `"SEGV_MAPERR (address not mapped)"`, `fault_address`: `"0x0"`
   - `user_frame`: `read_cal` at `crash_demo.c:6` with local `s = 0x0` and source context lines
   - `threads[]`: stacks for up to 64 threads
   - `provenance.verified`: `true`

> aside negative
> **Try Breaking Provenance:** Rebuild `crash_demo.c` and pass the *new* binary with the *old* `core_path` to `qnx_get_crash`. `qnx-kit` immediately refuses it with `core_mismatch` instead of printing misleading line numbers from the wrong build.

### Part B: Diagnose Deadlocks & Logs Without a Target Shell

Use `qnx_run_start`, `qnx_run_poll` (byte-cursor offsets), `qnx_pidin_parse(target=...)`, `qnx_hogs_top(target=...)`, `qnx_logs(target=..., min_severity="warning")`, and `qnx_process_stop(pid=...)`:

| QNX `pidin` Thread State | What It Means |
|---|---|
| `RECEIVE` | Normal idle server thread blocked in `MsgReceive()` waiting for clients. |
| `SEND` | Client called `MsgSend()` and server has not received it yet (`blocked_on` = server PID). |
| `REPLY` | Server received the message and has not called `MsgReply()` yet (`blocked_on` = server PID). |
| `MUTEX` | Thread waiting on a mutex owned by another thread (`pid-tid`). Look for priority inversion (`R01`/`R02`). |

`qnx_process_stop` inspects `/proc/<pid>/ctl` (`DCMD_PROC_INFO` creation `start_time` token + `/proc/<pid>/exefile`), refuses PID 1, `procnto*`, critical processes, and system directories (`/proc/boot`, `/bin`, `/sbin`, `/usr`, `/system`), and re-verifies identity right before `DCMD_PROC_SIGNAL`.

---

## 8. Capture `.kev` Trace Evidence, RTA & Statistical Comparison (`M5`)
Duration: 05:00

Every real-time performance claim in `qnx-agentic-kit` must be backed by `M5` evidence and tagged with its **Timing Grade**:
- **Grade A:** Bare-metal physical QNX hardware target
- **Grade B:** Hardware-accelerated hypervisor (KVM)
- **Grade C:** QEMU TCG / simulator / fixture — always emits `TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade`

1. **Ingest trace data (live `.kev` via `qnx_rt_capture_kev` or sample `traceprinter` text), compute RTA schedulability, and compare baseline vs candidate latencies:**
   ```bash
   python3 -c '
   from mcp.qnx_kit_server.modules.m05_evidence import (
       qnx_rt_capture_kev, qnx_rt_analyze, qnx_rt_schedulability, qnx_rt_compare, qnx_rt_report
   )
   sample = "\n".join([
       "t:1000 c:0 p:1 tid:2 PRIO=20 THRUNNING",
       "t:2200 c:0 p:1 tid:2 PRIO=20 THREADY",
       "t:11000 c:0 p:1 tid:2 PRIO=20 THRUNNING",
       "t:12350 c:0 p:1 tid:2 PRIO=20 THREADY",
   ])
   print("Ingest:", qnx_rt_capture_kev(traceprinter_text=sample, target="qemu_x86_64"))
   print("IPC:", qnx_rt_analyze("ipc_blocking", trace_source=sample, target="qemu_x86_64"))
   print("RTA:", qnx_rt_schedulability(trace_source=sample, target="qemu_x86_64"))
   print("Compare:", qnx_rt_compare(
       baseline_samples=[1400, 1450, 1390, 1420, 1410],
       candidate_samples=[980, 1010, 975, 990, 995],
       target="qemu_x86_64",
   ))
   rep = qnx_rt_report(trace_source=sample, output_path="/tmp/qak-rt-report.html", target="qemu_x86_64")
   print("Report written:", rep["output_path"], "Grade:", rep["timing_grade"])
   '
   ```
2. Open `/tmp/qak-rt-report.html` in a browser to inspect the embedded SVG latency histogram, RTA table, and `Grade C` caveat banner.

---

## 9. Autonomy Nonces, Cryptographic Ledger, Bundles & `QNX-Bench`
Duration: 04:00

1. **Test `L3` single-use HMAC-SHA256 approval nonces (`H8_autonomy_guard`):**
   ```bash
   TOKEN=$(python3 -c 'from cli.qak.approve import issue_token; print(issue_token("target_actuate")["token"])')
   echo "Issued token: ${TOKEN:0:24}..."
   ```
   - `H8_autonomy_guard` verifies the HMAC signature, binds it to the `target_actuate` operation, and marks the nonce spent in `~/.qnx_kit/used_nonces.jsonl` so replays fail closed.

2. **Record, verify, scrub, and bundle evidence:**
   ```bash
   python3 -m cli.qak ledger add --kind codelab --summary "Completed full QNX 8.0 codelab loop"
   python3 -m cli.qak ledger verify
   python3 -m cli.qak attest
   python3 -m cli.qak scrub "$QAK_LAB/work" --dry-run
   ```

3. **Run the 30-task, 7-harness `QNX-Bench` evaluation matrix & full test suite:**
   ```bash
   python3 -m bench.report_matrix --condition C4
   python3 -m unittest discover -s tests -v
   python3 -m pytest -q
   ```

**Checkpoint:**
- `qak ledger verify` returns `VALID`.
- `bench.report_matrix` outputs `tasks=30 pass@1=1.00 lint_clean=1.00 evidence=1.00` across all 7 harnesses.
- `unittest` and `pytest` report **25/25 PASS**.

---

## 10. Clean Up & Next Steps
Duration: 01:00

1. Stop any running target (`qnx_target_down`) and remove the temporary codelab workspace:
   ```bash
   rm -rf "$QAK_LAB"
   ```
2. **Continue exploring:**
   - [README.md](https://github.com/KhyatiNinad/qnx-agentic-kit/blob/main/README.md) — 53-tool MCP hierarchy, architecture diagrams, and security model
   - [implementation-plan-new.md](https://github.com/KhyatiNinad/qnx-agentic-kit/blob/main/implementation-plan-new.md) — v2 engineering architecture & roadmap
   - [test-plan.md](https://github.com/KhyatiNinad/qnx-agentic-kit/blob/main/test-plan.md) — L1–L11 test matrix
   - [codelab/codelab.md](https://github.com/KhyatiNinad/qnx-agentic-kit/blob/main/codelab/codelab.md) — 20-minute offline smoke lab
   - [QNX Codelabs Portal](https://qnx.github.io/codelabs/) — official QNX SDP 8.0 codelabs
