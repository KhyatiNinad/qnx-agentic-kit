# QNX Agentic Kit Harness Adapters

Adapters wire the `qnx-kit` MCP server (`qnx_kit_server.server`) and policy hooks (`H1`–`H8`) into supported AI coding harnesses.

## Supported Harnesses

| Harness | Tier | Config Generated | Hooks Supported |
|---|---|---|---|
| `claude` | 1 | `.mcp.json`, `.claude/settings.json` | H1–H8 (`SessionStart`, `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, `Stop`) |
| `cursor` | 1 | `.cursor/mcp.json`, `.cursor/hooks.json` | H1–H8 (`sessionStart`, `beforeShellExecution`, `beforeMCPExecution`, `afterFileEdit`, `beforeSubmitPrompt`, `stop`) |
| `codex` | 1 | `.codex/config.toml`, `.codex/hooks.json` | H1, H3, H5, H6, H7, H8 (shell-only; H2/H4 omitted) |
| `copilot` | 1 | `.vscode/mcp.json`, `.github/hooks/hooks.json` | H1–H8 (`preToolUse`, `postToolUse`, `stop`) |
| `antigravity` | 1 | `.agents/plugins/qnx-agentic-kit/{plugin.json,mcp_config.json,hooks.json}` | H1–H8 + Skills + Agents |
| `opencode` | 2 | `opencode.json`, `.opencode/skills/*/SKILL.md` | Local MCP + 14 Skills |
| `gemini-cli` | 2 | `.gemini/settings.json` | MCP tools (`mcpServers.qnx-kit`) |

## Install & Verify

```bash
python3 -m cli.qak install --client all --host wsl --dry-run
python3 -m cli.qak install --client claude --host linux
python3 harnesses/_base/verify.py
```

---
*QNX and Neutrino are registered trademarks of BlackBerry Limited. Not affiliated with or endorsed by BlackBerry Limited.*
