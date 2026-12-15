"""Smoke verifier for installed QNX Agentic Kit harness adapters.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import importlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

_KIT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_KIT_ROOT) not in sys.path:
    sys.path.insert(0, str(_KIT_ROOT))

TIER1 = ("claude", "cursor", "codex", "copilot", "antigravity")
TIER2 = ("opencode", "gemini-cli")
_MOD_MAP = {"gemini-cli": "gemini_cli"}


def verify_adapter(client: str, host_os: str = "linux") -> Dict[str, Any]:
    """Install adapter into a temporary workspace and verify generated configs/files."""
    mod_name = _MOD_MAP.get(client, client)
    adapter = importlib.import_module(f"harnesses.{mod_name}.adapter")
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp)
        written = adapter.install(ws, host_os=host_os, dry_run=False)
        invalid_json: List[str] = []
        missing: List[str] = []
        for f in written:
            p = Path(f)
            if not p.exists():
                missing.append(f)
                continue
            if p.suffix == ".json":
                try:
                    json.loads(p.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    invalid_json.append(f"{f}: {exc}")
            elif p.suffix == ".toml":
                content = p.read_text(encoding="utf-8")
                if "[mcp_servers.qnx-kit]" not in content:
                    invalid_json.append(f"{f}: missing [mcp_servers.qnx-kit]")
        ok = bool(written) and not missing and not invalid_json
        return {
            "client": client,
            "ok": ok,
            "files_written": len(written),
            "missing": missing,
            "invalid_json": invalid_json,
        }


def verify_all(host_os: str = "linux") -> Dict[str, Any]:
    results = [verify_adapter(c, host_os=host_os) for c in (*TIER1, *TIER2)]
    return {"all_passed": all(r["ok"] for r in results), "results": results}


if __name__ == "__main__":
    res = verify_all()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["all_passed"] else 1)
