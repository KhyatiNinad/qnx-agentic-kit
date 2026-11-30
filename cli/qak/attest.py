"""PR and build attestation JSON generator for qnx-agentic-kit (`qak attest`).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

try:
    from qak import __version__
    from qak.doctor import run_doctor
    from qak.ledger import add_entry, verify_chain
except ImportError:
    from cli.qak import __version__
    from cli.qak.doctor import run_doctor
    from cli.qak.ledger import add_entry, verify_chain


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_info(project_dir: Path) -> Dict[str, Any]:
    def _run(args: List[str]) -> Optional[str]:
        try:
            proc = subprocess.run(
                ["git", *args],
                cwd=str(project_dir),
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                return proc.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
        return None

    commit = _run(["rev-parse", "HEAD"])
    branch = _run(["rev-parse", "--abbrev-ref", "HEAD"])
    status_out = _run(["status", "--porcelain"])
    return {
        "available": commit is not None,
        "commit": commit,
        "branch": branch,
        "dirty": bool(status_out) if status_out is not None else None,
    }


def generate_attestation(
    project_dir: Optional[Path] = None,
    artifacts: Optional[Sequence[str | Path]] = None,
    ledger_path: Optional[Path] = None,
    subject: str = "qnx-agentic-kit-build",
) -> Dict[str, Any]:
    """Generate a structured build/PR attestation dictionary."""
    root = Path(project_dir) if project_dir else Path.cwd()
    art_list: List[Dict[str, Any]] = []
    for art in artifacts or []:
        p = Path(art)
        if not p.is_file():
            raise FileNotFoundError(f"Artifact not found: {art}")
        art_list.append(
            {
                "path": str(p),
                "size_bytes": p.stat().st_size,
                "sha256": _sha256_file(p),
            }
        )

    ledger_state = verify_chain(ledger_path)
    doc = run_doctor(brief=True)

    payload: Dict[str, Any] = {
        "schema_version": "1.0",
        "kit_version": __version__,
        "subject": subject,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "project_dir": str(root.resolve()),
        "git": _git_info(root),
        "environment": {
            "overall": doc.get("status"),
            "status": doc.get("status"),
            "sdp_loaded": doc.get("sdp_loaded"),
            "qcc": doc.get("qcc"),
            "kvm": doc.get("kvm"),
            "timing_grade": doc.get("timing_grade"),
        },
        "artifacts": art_list,
        "ledger": {
            "valid": ledger_state.get("valid"),
            "count": ledger_state.get("count"),
            "head_hash": ledger_state.get("head_hash"),
        },
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["attestation_hash"] = hashlib.sha256(canonical).hexdigest()
    return payload


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for `qak attest`."""
    parser = argparse.ArgumentParser(
        prog="qak attest",
        description="Generate a PR/build attestation JSON document.",
    )
    parser.add_argument("--project-dir", type=Path, default=None, help="Project directory (default: cwd)")
    parser.add_argument("--subject", default="qnx-agentic-kit-build", help="Attestation subject label")
    parser.add_argument("--artifact", action="append", default=[], help="Artifact file to include and hash")
    parser.add_argument("--ledger-path", type=Path, default=None, help="Override ledger JSONL path")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Write attestation JSON to file")
    parser.add_argument("--record", action="store_true", help="Record attestation in the evidence ledger")

    args = parser.parse_args(argv)
    try:
        attestation = generate_attestation(
            project_dir=args.project_dir,
            artifacts=args.artifact,
            ledger_path=args.ledger_path,
            subject=args.subject,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    text = json.dumps(attestation, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"[qak attest] Wrote attestation to {args.output}")
    else:
        print(text)

    if args.record:
        add_entry(
            kind="attest",
            summary=f"Attestation {args.subject} ({attestation['attestation_hash'][:12]})",
            metadata={"attestation_hash": attestation["attestation_hash"]},
            artifacts=args.artifact,
            ledger_path=args.ledger_path,
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
