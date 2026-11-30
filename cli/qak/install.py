"""Multi-harness installer CLI (`qak install`) for QNX Agentic Kit.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from typing import Any, Dict, List

SUPPORTED_CLIENTS = ("claude", "cursor", "codex", "copilot", "antigravity", "opencode", "gemini-cli")
SUPPORTED_HOSTS = ("wsl", "linux", "mac", "windows")

# Ensure qnx-agentic-kit root is on sys.path so `harnesses.<client>.adapter` resolves
_KIT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_KIT_ROOT) not in sys.path:
    sys.path.insert(0, str(_KIT_ROOT))

_CLIENT_MODULE_MAP = {
    "gemini-cli": "gemini_cli",
}


def _load_adapter(client: str) -> Any:
    """Dynamically import harnesses.<client>.adapter."""
    mod_client = _CLIENT_MODULE_MAP.get(client, client)
    return importlib.import_module(f"harnesses.{mod_client}.adapter")


def install_harness(
    client: str,
    host_os: str = "wsl",
    dry_run: bool = False,
    project_dir: Path | None = None,
) -> Dict[str, Any]:
    """Install QNX Agentic Kit hooks and MCP config for one or all harnesses.

    Returns:
        {
            "status": "ok" | "error",
            "client": client,
            "files_written": list[str],
            "errors": list[str],
        }
    """
    target_dir = Path(project_dir) if project_dir is not None else Path.cwd()
    files_written: List[str] = []
    errors: List[str] = []

    if host_os not in SUPPORTED_HOSTS:
        errors.append(
            f"Unsupported host OS '{host_os}'. Must be one of: {', '.join(SUPPORTED_HOSTS)}."
        )
        return {
            "status": "error",
            "client": client,
            "files_written": files_written,
            "errors": errors,
        }

    if client == "all":
        clients_to_install = list(SUPPORTED_CLIENTS)
    elif client in SUPPORTED_CLIENTS:
        clients_to_install = [client]
    else:
        errors.append(
            f"Unsupported client '{client}'. Must be one of: {', '.join(SUPPORTED_CLIENTS)}, all."
        )
        return {
            "status": "error",
            "client": client,
            "files_written": files_written,
            "errors": errors,
        }

    for c in clients_to_install:
        try:
            adapter = _load_adapter(c)
            written = adapter.install(target_dir, host_os=host_os, dry_run=dry_run)
            files_written.extend(written)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"[{c}] {exc}")

    return {
        "status": "ok" if not errors else "error",
        "client": client,
        "files_written": files_written,
        "errors": errors,
    }


def main(argv: List[str] | None = None) -> int:
    """CLI entry point for `qak install`."""
    parser = argparse.ArgumentParser(
        prog="qak install",
        description="Install qnx-kit MCP server and hooks for an AI agent harness.",
    )
    parser.add_argument(
        "--client",
        required=True,
        choices=[*SUPPORTED_CLIENTS, "all"],
        help="Target AI harness client (or 'all').",
    )
    parser.add_argument(
        "--host",
        default="wsl",
        choices=list(SUPPORTED_HOSTS),
        help="Host OS for MCP launcher command (default: wsl).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be written without modifying any files.",
    )
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=None,
        help="Project root directory (defaults to current working directory).",
    )

    args = parser.parse_args(argv)
    result = install_harness(
        client=args.client,
        host_os=args.host,
        dry_run=args.dry_run,
        project_dir=args.project_dir,
    )

    if result["errors"]:
        for err in result["errors"]:
            print(f"Error: {err}", file=sys.stderr)
        return 1

    action_word = "Would write" if args.dry_run else "Installed"
    print(f"[qak install] {action_word} {len(result['files_written'])} file(s) for '{args.client}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
