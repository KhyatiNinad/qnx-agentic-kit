# Multi-Harness Verification Report (Windows + WSL2 + QNX 8.0 QEMU)

**Directory:** `c:\SKAN\qnx-harness-adapter\qnx-agentic-kit-verified`  
**Target Environment:** Windows 11 + WSL2 (`Ubuntu-24.04`) + QNX SDP 8.0 (`~/qnx800`) + QNX 8.0 QSTI QEMU (`QNX qnxqemu 8.0.0 x86_64`, SSH `127.0.0.1:2222`)

## Summary Across All 7 Harnesses

| # | Harness | Tier | Configs Generated (`qak install --host wsl`) | Verification Result |
|---|---|---|---|---|
| 1 | `antigravity` | 1 | `.agents/plugins/qnx-agentic-kit/{plugin.json,mcp_config.json,hooks.json,skills/,agents/,rules/}` | Previously verified in Antigravity IDE; `verify.py` PASS |
| 2 | `codex` | 1 | `.codex/config.toml`, `.codex/hooks.json` | **Live E2E PASS (`codex-cli 0.178.0-alpha.5` & Codex Desktop):** `SessionStart`, `UserPromptSubmit` (`H6`), `Stop` hooks completed; `qnx_env_check` (`PASS`) and `qnx_rt_lint` (`R03`) executed via WSL2 MCP; confirmed working in Codex Desktop |
| 3 | `claude` | 1 | `.mcp.json`, `.claude/settings.json` (+ Claude Desktop MSIX `claude_desktop_config.json`) | **CLI Config & Hooks PASS (`claude.exe 2.1.346`):** `claude mcp list` detects `.mcp.json`; `H1`/`H2`/`H3`/`H6` hook commands verified with native Claude JSON envelopes (`H3` exits `2` + `permissionDecision: deny`). Live `claude -p` requires `claude auth login` (Claude Desktop configured separately) |
| 4 | `copilot` | 1 | `.vscode/mcp.json`, `.github/hooks/hooks.json` | **Live UI PASS (`VS Code 1.150.0` / `github.copilot-chat 0.78.0`):** `.vscode/mcp.json` (`servers.qnx-kit`) + `.github/hooks/hooks.json` verified working by user in VS Code |
| 5 | `gemini-cli` | 2 | `.gemini/settings.json` | **Configured & MCP Connected (`@google/gemini-cli 0.73.0`):** `gemini.cmd mcp list` reports `✓ qnx-kit ... Connected` via WSL2; `~/.gemini/settings.json` (`oauth-personal`) & `trustedFolders.json` configured; pending user browser OAuth login (`gemini.cmd`) or `GEMINI_API_KEY` for live `-p` run |
| 6 | `opencode` | 2 | `opencode.json`, `.opencode/skills/*/SKILL.md` (14 skills) | **Configured & MCP + Skills Connected (`opencode-ai 1.19.6`):** `opencode.cmd mcp list` reports `✓ qnx-kit connected`; `opencode.cmd debug skill` loads all 14 `qnx-*` skills; `~/.config/opencode/opencode.jsonc` wired with local `ollama` (`gemma4:e2b`, `qwen3:0.6b`). For fast tool-calling `opencode run`, run `opencode.cmd providers login` |
| 7 | `cursor` | 1 | `.cursor/mcp.json`, `.cursor/hooks.json` | **Live UI PASS (`Cursor 3.34.23` / Grok Build):** `.cursor/hooks.json` aligned with Cursor's `create-hook` spec (`beforeMCPExecution`, `beforeSubmitPrompt`, `permission: deny` + exit `2`); verified working by user in Cursor |

## Key Fixes Made in This Verified Copy

1. **Hook Protocol Compatibility (`hooks/policy/_protocol.py`, `h1`–`h8`):**
   - Added `normalize_payload()` to unwrap `tool_input.command`, `tool_input.file_path`, `tool_input.content`, and `cwd` from live Claude Code / Codex / Cursor hook envelopes while keeping `evaluate()` backward-compatible for unit tests.
   - Added `emit_hook_result()` to emit native hook JSON (`{"continue": true}`, `hookSpecificOutput.additionalContext`, `hookSpecificOutput.permissionDecision: "deny"` with exit code `2` on `PreToolUse` blocks).
2. **Cross-Platform Hook & MCP Launchers (`harnesses/_base/renderer.py`):**
   - Added `build_hook_command()`: uses explicit `wsl.exe -d Ubuntu-24.04 -- bash -lc "source ~/qnx800/qnxsdp-env.sh ..."` for `--host wsl` (avoiding `bash 'C:\...'` failures) and native `python` on `--host windows`.
   - Added `render_codex_toml()` for `.codex/config.toml`.
3. **Real Harness Config Formats & Filenames:**
   - **Claude (`harnesses/claude/adapter.py`):** Writes `.mcp.json` + `.claude/settings.json` (and updated `harnesses/claude/plugin/plugin.json`).
   - **Codex (`harnesses/codex/adapter.py`):** Writes `.codex/config.toml` (`[mcp_servers.qnx-kit]`) and `.codex/hooks.json` (`SessionStart`, `PreToolUse`, `UserPromptSubmit`, `Stop`).
   - **Copilot (`harnesses/copilot/adapter.py`):** Writes `.vscode/mcp.json` (`servers.qnx-kit`) and `.github/hooks/hooks.json`.
   - **Gemini CLI (`harnesses/gemini_cli/adapter.py`):** Writes `.gemini/settings.json` (`mcpServers.qnx-kit`).
   - **OpenCode (`harnesses/opencode/adapter.py`):** Writes `opencode.json` (`mcp.qnx-kit`, `type: "local"`) in addition to `.opencode/skills/*/SKILL.md`.
4. **Documentation & Registry Sync:**
   - Updated `harnesses/harness_registry.yaml`, `harnesses/_base/capability_matrix.yaml`, `harnesses/README.md`, `installation-guide.md`, `test-plan.md`, `repo.md`, `docs/codelab-qnx-agentic-kit.md`, and `codelab/codelab.md` (`53` tools, `30` tasks, `26` unit tests, and actual generated config filenames).

---
*QNX and Neutrino are trademarks of BlackBerry Limited. This project is an independent developer toolkit and is not affiliated with or endorsed by BlackBerry Limited.*
