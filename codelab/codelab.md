# QNX Agentic Kit — 20-Minute Hands-On Codelab

> **Trademark Notice**: "QNX" is used as a descriptive term only. This project is not affiliated with, sponsored by, or endorsed by BlackBerry Limited or QNX Software Systems. Do not use their official logos.

Welcome to the **QNX Agentic Kit (`qnx-agentic-kit`)** hands-on lab. In ~20 minutes you will walk through the complete deterministic real-time development loop:

`doctor` → `install` → `lint` → `build/replay` → `RT evidence` → `ledger/attest`

---

## Prerequisites

- Python 3.10+ (all `qak` CLI and `hooks/policy/` paths use Python stdlib only)
- WSL2 / Linux or macOS/Windows with `bash`
- Optional: QNX SDP 8.0 (`qnxsdp-env.sh`), `qcc`, QEMU, and KVM (offline **Replay** mode works without SDP or QEMU)

From the repository root, move into `qnx-agentic-kit/`:

```bash
cd qnx-agentic-kit
```

If `qak` is not installed on your `PATH` via `pip install -e .`, invoke it with `python3 -m cli.qak` (all commands below work identically either way).

---

## Step 1: Environment Doctor (~2 min)

Verify your host toolchain, QNX SDP 8.0 environment, compilers, QEMU, KVM, and utilities:

```bash
python3 -m cli.qak doctor --brief
```

For full diagnostics and JSON output (matching the `qnx_env_check` MCP tool):

```bash
python3 -m cli.qak doctor
python3 -m cli.qak doctor --json
```

> **Tip**: In CI or offline environments without QNX SDP 8.0 sourced, `doctor` reports `WARN | SDP: Not Sourced` and exits `0` so you can continue using offline lint, replay, and evidence tools.

---

## Step 2: Install Harness Integration (~3 min)

`qnx-agentic-kit` renders a single canonical source of truth (`skills/`, `hooks/`, `commands/`, `harnesses/`) into client-native configs for Claude Code, Cursor, Codex, Copilot, Antigravity, OpenCode, and Gemini CLI.

Preview what would be installed for Claude Code without writing files:

```bash
python3 -m cli.qak install --client claude --host wsl --dry-run
```

Notice the two generated artifacts:
1. `.claude/settings.json` — wires deterministic safety hooks `H1_session_start` through `H8_autonomy_guard`.
2. `claude_desktop_config.json` — registers the `qnx-kit` stdio MCP server (`python3 -m mcp.qnx_kit_server.server`).

You can also inspect or print MCP configuration directly with:

```bash
python3 -m cli.qak config --help
```

---

## Step 3: Deterministic Real-Time Lint (~3 min)

Before compiling or deploying, C/C++ changes are checked against Real-Time Lint Rules **R01–R09** (via the `H2_post_edit` hook or the `qnx_rt_lint` MCP tool).

Test the lint engine from Python or via MCP:

```bash
python3 -c '
from mcp.qnx_kit_server.modules.m03_lint import qnx_rt_lint, qnx_rt_lint_explain
bad = "void isr() { malloc(64); printf(\"tick\\n\"); }"
print(qnx_rt_lint(source_code=bad))
print(qnx_rt_lint_explain("R01"))
'
```

- `qnx_rt_lint` flags dynamic allocation (`R01`), blocking/non-RT calls in hot paths, unbounded locks, and other RT anti-patterns.
- `qnx_rt_lint_explain` returns the rule rationale, bad/good examples, fix guidance, and QNX 8.0 documentation link.

---

## Step 4: Build & Offline Replay (~4 min)

With `qnx-kit`, agents never guess target state. When QNX SDP 8.0 and QEMU/KVM are available, `qnx_target_up(driver="qemu")`, `qnx_build`, and `qnx_deploy_run` compile with `qcc` and execute on target.

When working offline (or in CI without QEMU), use the **Replay** driver (`driver="replay"`) and `qak replay`:

```bash
python3 -c '
from mcp.qnx_kit_server.modules.m04_build_run import qnx_target_up, qnx_target_status, qnx_logs, qnx_target_down
print(qnx_target_up(driver="replay"))
print(qnx_target_status(driver="replay"))
print(qnx_logs(driver="replay"))
print(qnx_target_down(driver="replay"))
'
```

The replay driver surfaces deterministic fixture outputs for `qnx_logs` and `qnx_get_crash` so you can validate workflows without a live hypervisor.

---

## Step 5: Real-Time Evidence & Schedulability (~4 min)

Every performance or timing claim requires a receipt. The M5 Evidence tools (`qnx_rt_trace_ingest`, `qnx_rt_analyze`, `qnx_rt_schedulability`, `qnx_rt_budget_check`, `qnx_rt_compare`, and `qnx_rt_report`) turn `.kev`/traceprinter/JSON traces into statistical and schedulability evidence:

```bash
python3 -c '
from mcp.qnx_kit_server.modules.m05_evidence import qnx_rt_schedulability, qnx_rt_compare
tasks = [
    {"name": "imu_rx", "period_us": 1000, "wcet_us": 120, "priority": 20},
    {"name": "ctrl_loop", "period_us": 2000, "wcet_us": 350, "priority": 15},
]
print("RTA:", qnx_rt_schedulability(tasks=tasks))
print("Compare:", qnx_rt_compare(
    baseline_samples=[102.0, 105.0, 101.0, 104.0, 103.0],
    candidate_samples=[88.0, 90.0, 87.0, 89.0, 91.0],
))
'
```

> **Timing Caveat (`TIMING_CAVEAT: QEMU timing is relative only`)**: QEMU/KVM measurements establish functional behavior and relative regressions (`timing_grade: qemu_relative`), never hard-RT WCET guarantees (`timing_grade: hardware_verified`).

---

## Step 6: Evidence Ledger, Scrubbing & Attestation (~4 min)

Record cryptographic receipts in the append-only SHA-256 hash-chained ledger (`~/.qnx_kit/ledger.jsonl`), verify chain integrity, and generate a PR/build attestation:

```bash
# Inspect ledger commands and current entries
python3 -m cli.qak ledger
python3 -m cli.qak ledger show

# Append a sample evidence entry and verify the hash chain
python3 -m cli.qak ledger add --kind codelab --summary "Completed SP-1 codelab smoke run"
python3 -m cli.qak ledger verify
```

Other evidence & safety utilities available in `qak`:
- `qak attest` — generate PR/build attestation JSON from ledger entries
- `qak scrub` — redact secrets (`API_KEY`, `TOKEN`, `PASSWORD`) and PII from logs or bundles
- `qak approve` — issue or verify signed L3 target-actuate approval tokens
- `qak bundle` / `qak replay` — package and offline-replay reproducible evidence bundles

---

## Step 7: Run the End-to-End Smoke Suite

Run the included codelab smoke script to verify the CLI and the 28-task QNX-Bench dry-run:

```bash
bash codelab/test.sh
```

Expected output includes:
- `[qak doctor]` status line
- `[qak install] Would write 2 file(s) for 'claude'.`
- `qak ledger` usage / status
- `QNX-Bench [dry-run] ... tasks=28 invalid=0`
