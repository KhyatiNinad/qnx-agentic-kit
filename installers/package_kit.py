#!/usr/bin/env python3
# QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""Standalone packager creating redistributable zip/tar.gz installers for qnx-agentic-kit."""

from __future__ import annotations

import argparse
import hashlib
import json
import tarfile
import zipfile
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parent.parent
INCLUDE_DIRS = ("mcp", "cli", "harnesses", "skills", "hooks", "bench")
INCLUDE_FILES = ("README.md", "pyproject.toml")


def collect_files() -> list[Path]:
    files: list[Path] = []
    for name in INCLUDE_FILES:
        p = KIT_ROOT / name
        if p.is_file():
            files.append(p)
    for dname in INCLUDE_DIRS:
        d = KIT_ROOT / dname
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                files.append(p)
    return files


def build_package(out_dir: Path, fmt: str = "zip") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    files = collect_files()
    manifest: dict[str, str] = {}
    for p in files:
        rel = p.relative_to(KIT_ROOT).as_posix()
        manifest[rel] = hashlib.sha256(p.read_bytes()).hexdigest()

    if fmt == "zip":
        pkg = out_dir / "qnx-agentic-kit-bundle.zip"
        with zipfile.ZipFile(pkg, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for p in files:
                zf.write(p, arcname=f"qnx-agentic-kit/{p.relative_to(KIT_ROOT).as_posix()}")
            zf.writestr("qnx-agentic-kit/MANIFEST.sha256.json", json.dumps(manifest, indent=2) + "\n")
    else:
        pkg = out_dir / "qnx-agentic-kit-bundle.tar.gz"
        with tarfile.open(pkg, "w:gz") as tf:
            for p in files:
                tf.add(p, arcname=f"qnx-agentic-kit/{p.relative_to(KIT_ROOT).as_posix()}")

    mf = out_dir / "qnx-agentic-kit-bundle.sha256.json"
    mf.write_text(json.dumps({"package": pkg.name, "sha256": hashlib.sha256(pkg.read_bytes()).hexdigest(),
                              "file_count": len(files)}, indent=2) + "\n", encoding="utf-8")
    return pkg, mf


def main() -> int:
    parser = argparse.ArgumentParser(description="Package qnx-agentic-kit standalone installer archive")
    parser.add_argument("--out-dir", type=Path, default=KIT_ROOT / "installers" / "dist")
    parser.add_argument("--format", choices=("zip", "tar.gz"), default="zip")
    args = parser.parse_args()
    pkg, mf = build_package(args.out_dir, args.format)
    print(f"PACKAGED: {pkg} (manifest: {mf})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
