"""CLI wrapper (`qak lint`) over Module M3 Real-Time Lint Engine.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

_KIT_ROOT = Path(__file__).resolve().parent.parent.parent
_MCP_DIR = _KIT_ROOT / "mcp"
if str(_MCP_DIR) not in sys.path:
    sys.path.insert(0, str(_MCP_DIR))

from qnx_kit_server.modules.m03_lint.tools import qnx_rt_lint  # noqa: E402

_SOURCE_EXTS = {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"}


def _collect_targets(paths: List[str]) -> List[Path]:
    out: List[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in _SOURCE_EXTS:
                    out.append(child)
        else:
            out.append(p)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="qak lint",
        description="Run QNX 8.0 real-time static lint rules (R01-R09) on C/C++ files or directories.",
    )
    parser.add_argument("paths", nargs="+", help="C/C++ file(s) or directory(ies) to lint")
    parser.add_argument("--changed", action="store_true", help="Only report findings on lines changed in git diff")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--strict-warnings", action="store_true", help="Fail non-zero on warnings as well as errors")
    args = parser.parse_args(argv)

    targets = _collect_targets(args.paths)
    results = []
    has_errors = False
    has_findings = False

    for target in targets:
        res = qnx_rt_lint(file_path=str(target), changed_only=args.changed)
        results.append({"file": str(target), **res})
        if res.get("error"):
            has_errors = True
        for f in res.get("findings", []):
            if not f.get("suppressed"):
                has_findings = True
                if f.get("severity") == "error":
                    has_errors = True

    if args.json:
        print(json.dumps({"files": results, "clean": not has_findings and not has_errors}, indent=2))
    else:
        for item in results:
            if item.get("error"):
                print(f"[ERROR] {item['file']}: {item['error']}", file=sys.stderr)
                continue
            for f in item.get("findings", []):
                if f.get("suppressed"):
                    continue
                print(f"{item['file']}:{f['line_no']}:{f['col_no']}: {f['severity']} [{f['rule_id']}] {f['message']}")
        if not has_findings and not has_errors:
            print(f"qak lint: 0 findings across {len(results)} file(s).")

    if has_errors or (args.strict_warnings and has_findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
