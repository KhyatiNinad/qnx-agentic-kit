"""
Python project validation/packaging adapter for QNX 8.0 (`python3` stdlib / compileall).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List


class PythonAdapter:
    """LanguageAdapter for Python packages (`pyproject.toml` or `setup.py`)."""

    def detect(self, project_dir: str) -> bool:
        root = Path(project_dir)
        return (root / "pyproject.toml").is_file() or (root / "setup.py").is_file()

    def build(self, project_dir: str, arch: str = "x86_64", mode: str = "debug") -> Dict[str, Any]:
        del arch, mode
        root = Path(project_dir)
        py = sys.executable or shutil.which("python3") or "python3"
        cmd = [py, "-m", "compileall", "-q", str(root)]
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=120, check=False)
        artifacts: List[str] = [str(p) for p in sorted(root.rglob("*.pyc"))[:50]]
        return {
            "status": "ok" if proc.returncode == 0 else "error",
            "cmd": " ".join(cmd),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "artifacts": artifacts,
            "exit_code": proc.returncode,
        }

    def clean(self, project_dir: str) -> Dict[str, Any]:
        root = Path(project_dir)
        removed = 0
        for cache_dir in root.rglob("__pycache__"):
            if cache_dir.is_dir():
                shutil.rmtree(cache_dir, ignore_errors=True)
                removed += 1
        return {"status": "ok", "cleaned_pycache_dirs": removed}
