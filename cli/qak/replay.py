"""Offline evidence bundle replayer (`qak replay`).

Verifies bundle manifest SHA-256 digests safely (preventing Zip Slip and path
traversal), checks any embedded evidence ledger, and replays recorded target
fixtures offline via ``ReplayDriver``.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from qak.ledger import verify_chain
except ImportError:
    from cli.qak.ledger import verify_chain

_KIT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_KIT_ROOT) not in sys.path:
    sys.path.insert(0, str(_KIT_ROOT))


def _safe_resolve_under(root: Path, rel_path: str) -> Path:
    if not rel_path:
        raise ValueError("Empty archive member path")
    candidate_rel = Path(rel_path)
    if candidate_rel.is_absolute():
        raise ValueError(f"Absolute archive path forbidden: {rel_path}")
    resolved_root = root.resolve()
    resolved_target = (resolved_root / candidate_rel).resolve()
    if not resolved_target.is_relative_to(resolved_root) or resolved_target == resolved_root:
        raise ValueError(f"Path traversal detected in bundle entry: {rel_path}")
    return resolved_target


def _extract_bundle(bundle_path: Path, dest_dir: Path) -> None:
    if bundle_path.is_dir():
        raise ValueError("Directory passed to _extract_bundle")
    name = bundle_path.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(bundle_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    target_dir = _safe_resolve_under(dest_dir, info.filename)
                    target_dir.mkdir(parents=True, exist_ok=True)
                    continue
                # Reject symlinks in zip external_attr (POSIX S_IFLNK = 0o120000)
                if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError(f"Symlink entry forbidden in zip bundle: {info.filename}")
                target_file = _safe_resolve_under(dest_dir, info.filename)
                target_file.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_fh, target_file.open("wb") as dst_fh:
                    shutil.copyfileobj(src_fh, dst_fh)
    elif name.endswith(".tar.gz") or name.endswith(".tgz") or name.endswith(".tar"):
        with tarfile.open(bundle_path, "r:*") as tf:
            tf.extractall(dest_dir, filter="data")
    else:
        raise ValueError(f"Unsupported bundle extension: {bundle_path.name}")


def replay_bundle(bundle_path: str | Path, verify_only: bool = False) -> Dict[str, Any]:
    """Verify and replay an evidence bundle (.tar.gz, .zip, or directory)."""
    src = Path(bundle_path)
    if not src.exists():
        return {"status": "error", "valid": False, "error": f"Bundle not found: {src}", "errors": [f"Bundle not found: {src}"]}

    if src.is_dir():
        return _replay_dir(src, verify_only=verify_only)

    with tempfile.TemporaryDirectory(prefix="qak_replay_") as tmp:
        tmp_dir = Path(tmp)
        try:
            _extract_bundle(src, tmp_dir)
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "valid": False, "error": f"Failed to extract bundle: {exc}", "errors": [str(exc)]}
        return _replay_dir(tmp_dir, verify_only=verify_only)


def _replay_dir(root: Path, verify_only: bool = False) -> Dict[str, Any]:
    errors: List[str] = []
    manifest_path = root / "manifest.json"
    verified_files = 0

    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            return {"status": "error", "valid": False, "error": f"Invalid manifest.json: {exc}", "errors": [str(exc)]}
        if not isinstance(manifest, dict):
            return {"status": "error", "valid": False, "error": "manifest.json must be a JSON object", "errors": ["Invalid manifest"]}
        for entry in manifest.get("files", []):
            rel = str(entry.get("path", ""))
            try:
                target = _safe_resolve_under(root, rel)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if not target.is_file():
                errors.append(f"Missing bundled file: {rel}")
                continue
            actual_hash = hashlib.sha256(target.read_bytes()).hexdigest()
            if actual_hash != entry.get("sha256"):
                errors.append(f"SHA-256 mismatch for {rel}")
            else:
                verified_files += 1

    ledger_result: Optional[Dict[str, Any]] = None
    ledger_file = root / "ledger.jsonl"
    if ledger_file.is_file():
        ledger_result = verify_chain(ledger_file)
        if not ledger_result.get("valid"):
            errors.extend(ledger_result.get("errors", []))

    replay_summary: Optional[Dict[str, Any]] = None
    if not verify_only:
        try:
            from mcp.qnx_kit_server.modules.m04_build_run.target_drivers.replay import ReplayDriver

            drv = ReplayDriver(fixture_dir=str(root))
            up_res = drv.up()
            status_res = drv.status()
            logs_res = drv.fetch_logs()
            down_res = drv.down()
            replay_summary = {
                "driver": "replay",
                "up": up_res.get("status"),
                "status": status_res.get("status"),
                "logs_present": bool(logs_res),
                "down": down_res.get("status"),
            }
        except Exception as exc:  # noqa: BLE001
            errors.append(f"ReplayDriver failed: {exc}")
            replay_summary = {"driver": "replay", "error": str(exc)}

    return {
        "status": "ok" if not errors else "error",
        "valid": len(errors) == 0,
        "verified_files": verified_files,
        "ledger": ledger_result,
        "replay": replay_summary,
        "errors": errors,
    }


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for `qak replay`."""
    parser = argparse.ArgumentParser(
        prog="qak replay",
        description="Verify and replay a recorded evidence bundle offline.",
    )
    parser.add_argument("bundle", type=Path, help="Path to .tar.gz, .zip, or extracted bundle directory")
    parser.add_argument("--verify-only", action="store_true", help="Only verify hashes and ledger without driver replay")
    parser.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args(argv)
    res = replay_bundle(args.bundle, verify_only=args.verify_only)

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        state = "OK" if res.get("valid") else "FAILED"
        print(f"[qak replay] {state} | verified_files={res.get('verified_files', 0)}")
        for err in res.get("errors", []):
            print(f"  - {err}", file=sys.stderr)
        if res.get("error"):
            print(f"Error: {res['error']}", file=sys.stderr)

    return 0 if res.get("status") == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
