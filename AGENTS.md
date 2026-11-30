# QNX Agentic Kit (`qnx-agentic-kit`) — Repository Contract

> **Trademark Notice**: QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

## Overview
- **Package**: `qnx_agentic_kit` | **CLI**: `qak` | **MCP Server**: `qnx-kit`
- **Target**: QNX Neutrino RTOS 8.0 (x86_64 & aarch64) via QNX SDP 8.0 (`QNX_HOST`, `QNX_TARGET`).
- **Stdlib-First**: `cli/qak/` and `hooks/policy/` MUST use Python 3.10+ stdlib only (no external packages).

## Evidence Discipline
1. **Never guess**: Ground all QNX 8.0 APIs, headers, errnos, and utilities in `qnx_docs_search` / `qnx_api_lookup`.
2. **Every claim needs a receipt**: Builds, lint runs, QEMU boots, and `.kev` trace analyses must record SHA-256 chained entries in `~/.qnx_kit/ledger.jsonl` (`qak ledger`).
3. **RT Lint First**: C/C++ changes must pass `qnx_rt_lint` (Rules R01–R09) before completion.
4. **Autonomy & Safety**: Default autonomy is `L1` (`qak-policy.yaml`). Never run `rm -rf /`, `mkfs`, unapproved `ssh` target writes, or expose `API_KEY`/`TOKEN`/`PASSWORD`.

## Timing Caveat
`TIMING_CAVEAT: QEMU timing is relative only` — QEMU/KVM measurements establish functional behavior and relative trends, never hard-RT WCET guarantees. Label evidence with `timing_grade: qemu_relative` vs `hardware_verified`.

## Naming Conventions
- MCP tools: `qnx_*` (general/docs/build/introspect) and `qnx_rt_*` (lint/trace/RTA/report).
- Hooks: `H1_session_start` .. `H8_autonomy_guard` in `hooks/policy/h1_*.py` .. `h8_*.py`.
- Skills: `skills/<kebab-name>/SKILL.md` | Commands: `commands/<kebab-name>.md` | Agents: `agents/<kebab-name>.md`.
