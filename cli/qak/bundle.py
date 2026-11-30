"""Reproducible evidence bundle creator (`qak bundle`).

Packages logs, traces, attestations, and the evidence ledger into a
deterministic ``.tar.gz`` or ``.zip`` archive with a ``manifest.json``
containing SHA-256 digests of every included file.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import sys
import tarfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from qak import __version__
    from qak.ledger import default_ledger_path
    from qak.scrub import scrub_text
except ImportError:
    from cli.qak import __version__
    from cli.qak.ledger import default_ledger_path
    from cli.qak.scrub import scrub_text

_TEXT_SUFFIXES = {".txt", ".log", ".json", ".jsonl", ".yaml", ".yml", ".md", ".c", ".h", ".cpp", ".html", ".svg", ".csv"}


def _source_epoch() -> int:
    raw = os.environ.get("SOURCE_DATE_EPOCH")
    if raw and raw.isdigit():
        return int(raw)
    return 0


def _collect_files(
    inputs: Sequence[Path],
    include_ledger: bool = True,
    ledger_path: Optional[Path] = None,
    scrub: bool = False,
) -> List[Tuple[str, bytes]]:
    collected: Dict[str, bytes] = {}

    def _add_file(arcname: str, path: Path) -> None:
        norm = arcname.replace("\\", "/")
        if norm in collected:
            stem = Path(norm).stem
            suffix = Path(norm).suffix
            parent = Path(norm).parent.as_posix()
            idx = 2
            while True:
                cand_name = f"{stem}_{idx}{suffix}"
                cand = f"{parent}/{cand_name}" if parent != "." else cand_name
                if cand not in collected:
                    norm = cand
                    break
                idx += 1
        data = path.read_bytes()
        if scrub and path.suffix.lower() in _TEXT_SUFFIXES:
            cleaned, _ = scrub_text(data.decode("utf-8", errors="replace"))
            data = cleaned.encode("utf-8")
        collected[norm] = data

    for item in inputs:
        p = Path(item)
        if not p.exists():
            raise FileNotFoundError(f"Input path not found: {item}")
        if p.is_file():
            _add_file(p.name, p)
        elif p.is_dir():
            base = p.resolve()
            for child in sorted(base.rglob("*")):
                if child.is_file():
                    rel = child.relative_to(base.parent).as_posix()
                    _add_file(rel, child)

    if include_ledger:
        lp = Path(ledger_path) if ledger_path else default_ledger_path()
        if lp.is_file():
            _add_file("ledger.jsonl", lp)

    return sorted(collected.items(), key=lambda kv: kv[0])


def create_bundle(
    inputs: Sequence[str | Path],
    output_path: str | Path,
    fmt: str = "tar.gz",
    scrub: bool = False,
    include_ledger: bool = True,
    ledger_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Create a reproducible evidence bundle (.tar.gz or .zip)."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    epoch = _source_epoch()

    items = _collect_files(
        [Path(i) for i in inputs],
        include_ledger=include_ledger,
        ledger_path=ledger_path,
        scrub=scrub,
    )

    manifest_files = [
        {
            "path": arcname,
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        for arcname, data in items
    ]
    manifest = {
        "schema_version": "1.0",
        "kit_version": __version__,
        "scrubbed": scrub,
        "file_count": len(manifest_files),
        "files": manifest_files,
    }
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    all_entries = sorted([*items, ("manifest.json", manifest_bytes)], key=lambda kv: kv[0])

    fmt_norm = fmt.lower().lstrip(".")
    if fmt_norm in ("tar.gz", "tgz"):
        raw_tar = io.BytesIO()
        with tarfile.open(fileobj=raw_tar, mode="w") as tf:
            for arcname, data in all_entries:
                info = tarfile.TarInfo(name=arcname)
                info.size = len(data)
                info.mtime = epoch
                info.mode = 0o644
                info.uid = 0
                info.gid = 0
                info.uname = "root"
                info.gname = "root"
                tf.addfile(info, io.BytesIO(data))
        with out.open("wb") as fh:
            with gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=epoch) as gz:
                gz.write(raw_tar.getvalue())
    elif fmt_norm == "zip":
        with zipfile.ZipFile(out, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for arcname, data in all_entries:
                zi = zipfile.ZipInfo(filename=arcname, date_time=(1980, 1, 1, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                zf.writestr(zi, data)
    else:
        raise ValueError(f"Unsupported bundle format '{fmt}'. Use 'tar.gz' or 'zip'.")

    bundle_sha = hashlib.sha256(out.read_bytes()).hexdigest()
    return {
        "status": "ok",
        "output_path": str(out),
        "format": fmt_norm,
        "file_count": len(all_entries),
        "bundle_sha256": bundle_sha,
        "scrubbed": scrub,
    }


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for `qak bundle`."""
    parser = argparse.ArgumentParser(
        prog="qak bundle",
        description="Create a reproducible evidence bundle (.tar.gz or .zip).",
    )
    parser.add_argument("--output", "-o", required=True, type=Path, help="Output archive path")
    parser.add_argument("--input", "-i", action="append", default=[], help="Input file or directory (repeatable)")
    parser.add_argument(
        "--format",
        dest="fmt",
        default="tar.gz",
        choices=["tar.gz", "tgz", "zip"],
        help="Archive format (default: tar.gz)",
    )
    parser.add_argument("--scrub", action="store_true", help="Redact secrets/PII in bundled text files")
    parser.add_argument("--no-ledger", action="store_true", help="Do not include ~/.qnx_kit/ledger.jsonl")
    parser.add_argument("--ledger-path", type=Path, default=None, help="Override ledger JSONL path")
    parser.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args(argv)
    try:
        res = create_bundle(
            inputs=args.input,
            output_path=args.output,
            fmt=args.fmt,
            scrub=args.scrub,
            include_ledger=not args.no_ledger,
            ledger_path=args.ledger_path,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(
            f"[qak bundle] Created {res['output_path']} "
            f"({res['file_count']} files, sha256={res['bundle_sha256'][:12]})"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
