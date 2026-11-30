"""Evidence ledger for qnx-agentic-kit (`qak ledger`).

Maintains an append-only SHA-256 hash-chained JSONL ledger in
``~/.qnx_kit/ledger.jsonl`` (overridable via ``QNX_KIT_LEDGER_PATH`` or
``--ledger-path``).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence

GENESIS_PREV_HASH = "0" * 64


@contextlib.contextmanager
def _ledger_lock(path: Path) -> Iterator[None]:
    lock_path = path.with_suffix(".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as fh:
        if os.name == "nt":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def default_ledger_path() -> Path:
    """Return the default ledger JSONL path."""
    override = os.environ.get("QNX_KIT_LEDGER_PATH")
    if override:
        return Path(override)
    return Path.home() / ".qnx_kit" / "ledger.jsonl"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _compute_entry_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(
        {
            "seq": payload["seq"],
            "timestamp": payload["timestamp"],
            "kind": payload["kind"],
            "summary": payload["summary"],
            "metadata": payload.get("metadata", {}),
            "artifact_hashes": payload.get("artifact_hashes", {}),
            "prev_hash": payload["prev_hash"],
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def load_entries(ledger_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load all entries from the ledger JSONL file."""
    path = Path(ledger_path) if ledger_path else default_ledger_path()
    if not path.is_file():
        return []
    entries: List[Dict[str, Any]] = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Corrupt JSON at line {lineno}: {exc}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"Expected JSON object at line {lineno}")
        entries.append(obj)
    return entries


def add_entry(
    kind: str,
    summary: str,
    metadata: Optional[Dict[str, Any]] = None,
    artifacts: Optional[Sequence[str | Path]] = None,
    ledger_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Append a new hash-chained entry to the evidence ledger."""
    path = Path(ledger_path) if ledger_path else default_ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    artifact_hashes: Dict[str, str] = {}
    for art in artifacts or []:
        art_path = Path(art)
        if not art_path.is_file():
            raise FileNotFoundError(f"Artifact not found: {art}")
        artifact_hashes[str(art_path)] = _sha256_file(art_path)

    with _ledger_lock(path):
        existing = load_entries(path)
        if existing:
            last = existing[-1]
            seq = int(last.get("seq", len(existing))) + 1
            prev_hash = str(last.get("entry_hash", GENESIS_PREV_HASH))
        else:
            seq = 1
            prev_hash = GENESIS_PREV_HASH

        entry: Dict[str, Any] = {
            "seq": seq,
            "timestamp": _utc_now(),
            "kind": kind,
            "summary": summary,
            "metadata": dict(metadata or {}),
            "artifact_hashes": artifact_hashes,
            "prev_hash": prev_hash,
        }
        entry["entry_hash"] = _compute_entry_hash(entry)

        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
            fh.flush()

    return entry


def verify_chain(ledger_path: Optional[Path] = None) -> Dict[str, Any]:
    """Verify the SHA-256 hash chain of the evidence ledger."""
    path = Path(ledger_path) if ledger_path else default_ledger_path()
    if not path.is_file():
        return {
            "status": "ok",
            "valid": True,
            "count": 0,
            "ledger_path": str(path),
            "head_hash": None,
            "errors": [],
        }

    try:
        entries = load_entries(path)
    except ValueError as exc:
        return {
            "status": "error",
            "valid": False,
            "count": 0,
            "ledger_path": str(path),
            "head_hash": None,
            "errors": [str(exc)],
        }

    errors: List[str] = []
    expected_prev = GENESIS_PREV_HASH
    for idx, entry in enumerate(entries, start=1):
        if entry.get("seq") != idx:
            errors.append(f"Line {idx}: expected seq {idx}, got {entry.get('seq')}")
        if entry.get("prev_hash") != expected_prev:
            errors.append(
                f"Line {idx}: prev_hash mismatch (expected {expected_prev[:12]}..., "
                f"got {str(entry.get('prev_hash'))[:12]}...)"
            )
        recomputed = _compute_entry_hash(entry)
        if entry.get("entry_hash") != recomputed:
            errors.append(
                f"Line {idx}: entry_hash mismatch (expected {recomputed[:12]}..., "
                f"got {str(entry.get('entry_hash'))[:12]}...)"
            )
        expected_prev = str(entry.get("entry_hash", ""))

    return {
        "status": "ok" if not errors else "error",
        "valid": len(errors) == 0,
        "count": len(entries),
        "ledger_path": str(path),
        "head_hash": entries[-1].get("entry_hash") if entries else None,
        "errors": errors,
    }


def _parse_kv(items: Sequence[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"Expected key=value metadata, got '{item}'")
        k, v = item.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for `qak ledger`."""
    parser = argparse.ArgumentParser(
        prog="qak ledger",
        description="Manage and verify the SHA-256 evidence ledger.",
    )
    sub = parser.add_subparsers(dest="action", help="Ledger actions")

    p_add = sub.add_parser("add", help="Append a new evidence entry")
    p_add.add_argument("--kind", required=True, help="Entry kind (e.g. build, lint, trace, attest)")
    p_add.add_argument("--summary", required=True, help="Short human-readable summary")
    p_add.add_argument("--artifact", action="append", default=[], help="Artifact file path to hash")
    p_add.add_argument("--meta", action="append", default=[], help="Metadata key=value pair")
    p_add.add_argument("--ledger-path", type=Path, default=None, help="Override ledger JSONL path")
    p_add.add_argument("--json", action="store_true", help="Output JSON")

    p_show = sub.add_parser("show", help="Display ledger entries")
    p_show.add_argument("--limit", type=int, default=20, help="Max recent entries to show")
    p_show.add_argument("--ledger-path", type=Path, default=None, help="Override ledger JSONL path")
    p_show.add_argument("--json", action="store_true", help="Output JSON")

    p_verify = sub.add_parser("verify", help="Verify SHA-256 hash chain integrity")
    p_verify.add_argument("--ledger-path", type=Path, default=None, help="Override ledger JSONL path")
    p_verify.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args(argv)
    if not args.action:
        parser.print_help()
        return 0

    if args.action == "add":
        try:
            meta = _parse_kv(args.meta)
            entry = add_entry(
                kind=args.kind,
                summary=args.summary,
                metadata=meta,
                artifacts=args.artifact,
                ledger_path=args.ledger_path,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(entry, indent=2))
        else:
            print(
                f"[qak ledger] Added #{entry['seq']} ({entry['kind']}) "
                f"hash={entry['entry_hash'][:12]}"
            )
        return 0

    if args.action == "show":
        try:
            entries = load_entries(args.ledger_path)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        subset = entries[-args.limit :] if args.limit and args.limit > 0 else entries
        if args.json:
            print(json.dumps(subset, indent=2))
        elif not subset:
            print("[qak ledger] Ledger is empty.")
        else:
            for e in subset:
                print(
                    f"#{e.get('seq')} {e.get('timestamp')} [{e.get('kind')}] "
                    f"{e.get('summary')} ({str(e.get('entry_hash', ''))[:12]})"
                )
        return 0

    if args.action == "verify":
        res = verify_chain(args.ledger_path)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            state = "VALID" if res["valid"] else "INVALID"
            print(f"[qak ledger] {state} | entries={res['count']} | path={res['ledger_path']}")
            for err in res["errors"]:
                print(f"  - {err}", file=sys.stderr)
        return 0 if res["valid"] else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
