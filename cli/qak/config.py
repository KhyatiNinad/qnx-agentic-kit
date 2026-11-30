"""MCP configuration generator wrapper (`qak config`).

Wraps ``harnesses._base.renderer.render_mcp_config`` to print or write
client-specific MCP server configuration files.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

_KIT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_KIT_ROOT) not in sys.path:
    sys.path.insert(0, str(_KIT_ROOT))

from harnesses._base.renderer import render_mcp_config  # noqa: E402

CONFIG_CLIENTS = ("claude", "cursor", "codex", "gemini-cli", "copilot", "antigravity")
CONFIG_HOSTS = ("wsl", "linux", "mac", "windows")


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for `qak config`."""
    parser = argparse.ArgumentParser(
        prog="qak config",
        description="Print or write MCP server configuration for an AI harness.",
    )
    parser.add_argument(
        "--client",
        required=True,
        choices=list(CONFIG_CLIENTS),
        help="Target AI harness client",
    )
    parser.add_argument(
        "--host",
        default="wsl",
        choices=list(CONFIG_HOSTS),
        help="Host OS for MCP launcher command (default: wsl)",
    )
    parser.add_argument("--output", "-o", type=Path, default=None, help="Write JSON config to file")
    parser.add_argument("--compact", action="store_true", help="Print compact single-line JSON")

    args = parser.parse_args(argv)
    cfg = render_mcp_config(args.client, host_os=args.host)
    text = json.dumps(cfg, indent=None if args.compact else 2)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"[qak config] Wrote {args.client} config to {args.output}")
    else:
        print(text)

    return 0


if __name__ == "__main__":
    sys.exit(main())
