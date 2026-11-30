# QNX Agentic Kit Harness Adapters

Adapters wire the `qnx-kit` MCP server (`qnx_kit_server.server`) and policy hooks (`H1`–`H8`) into supported AI coding harnesses.

## Supported Harnesses

| Harness | Tier | Config Generated | Hooks Supported |
|---|---|---|---|
| `claude` | 1 | `.mcp.json`, `.claude/settings.json` | H1–H8 (`hooks.<Event>[].hooks[]`) |
| `cursor` | 1 | `.cursor/mcp.json`, `.cursor/hooks.json` | H1–H8 (`beforeShellExecution`, `afterFileEdit`, `stop`) |
| `codex` | 1 | `.codex/mcp.json`, `.codex/hooks.json` | H1, H3, H5, H6, H7, H8 (shell-only; H2/H4 omitted) |
| `copilot` | 1 | `.vscode/mcp.json`, `.github/hooks/hooks.json` | H1–H8 (`preToolUse`, `postToolUse`, `stop`) |
| `antigravity` | 1 | `.gemini/config/plugins/qnx-agentic-kit/{plugin.json,mcp_servers.json}` | H1–H8 + Skills |
| `opencode` | 2 | `.opencode/skills/*/SKILL.md` | Skills only (no hook engine) |
| `gemini-cli` | 2 | `.gemini/gemini_mcp.json` | MCP tools only |

## Install & Verify

```bash
python3 cli/qak install --client all --host wsl --dry-run
python3 cli/qak install --client claude --host linux
python3 harnesses/_base/verify.py
```

---
*QNX and Neutrino are registered trademarks of BlackBerry Limited. Not affiliated with or endorsed by BlackBerry Limited.*
