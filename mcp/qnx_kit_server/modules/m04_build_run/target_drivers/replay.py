"""
Deterministic replay target driver for offline/CI testing.

Serves pre-recorded outputs from a fixture directory or in-memory dictionary.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .driver_base import TargetDriver


class ReplayDriver(TargetDriver):
    """Deterministic TargetDriver backed by fixture files or an in-memory dict."""

    def __init__(
        self,
        fixture_dir: Optional[str] = None,
        fixtures: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.fixture_dir = Path(fixture_dir) if fixture_dir else None
        self._fixtures: Dict[str, Any] = dict(fixtures) if fixtures else {}
        if self.fixture_dir and self.fixture_dir.is_dir():
            self._load_fixture_dir(self.fixture_dir)

        self._running = False
        self._deployed: Dict[str, str] = {}
        self._history: List[str] = []

    def _load_fixture_dir(self, directory: Path) -> None:
        manifest = directory / "replay.json"
        if manifest.is_file():
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._fixtures.update(data)
            except (OSError, json.JSONDecodeError):
                pass
        for json_file in sorted(directory.glob("*.json")):
            if json_file.name == "replay.json":
                continue
            try:
                data = json.loads(json_file.read_text(encoding="utf-8"))
                self._fixtures.setdefault(json_file.stem, data)
            except (OSError, json.JSONDecodeError):
                pass

    def _get_fixture(self, key: str, default: Dict[str, Any]) -> Dict[str, Any]:
        val = self._fixtures.get(key)
        if isinstance(val, dict):
            return dict(val)
        return dict(default)

    def up(self) -> Dict[str, Any]:
        self._running = True
        self._history.append("up")
        return self._get_fixture(
            "up",
            {"status": "running", "driver": "replay", "replayed": True},
        )

    def down(self) -> Dict[str, Any]:
        self._running = False
        self._history.append("down")
        return self._get_fixture(
            "down",
            {"status": "stopped", "driver": "replay", "replayed": True},
        )

    def status(self) -> Dict[str, Any]:
        default_status = "running" if self._running else "stopped"
        return self._get_fixture(
            "status",
            {
                "status": default_status,
                "driver": "replay",
                "deployed_count": len(self._deployed),
                "replayed": True,
            },
        )

    def deploy(self, local_path: str, remote_path: str) -> Dict[str, Any]:
        self._deployed[remote_path] = local_path
        self._history.append(f"deploy:{local_path}->{remote_path}")
        return self._get_fixture(
            "deploy",
            {
                "status": "ok",
                "driver": "replay",
                "local_path": local_path,
                "remote_path": remote_path,
                "exit_code": 0,
                "replayed": True,
            },
        )

    def run_cmd(self, cmd: str, timeout_s: int = 30) -> Dict[str, Any]:
        self._history.append(f"run_cmd:{cmd}")
        commands = self._fixtures.get("commands")
        if isinstance(commands, dict) and cmd in commands:
            entry = dict(commands[cmd])
            entry.setdefault("cmd", cmd)
            entry.setdefault("driver", "replay")
            entry.setdefault("replayed", True)
            return entry
        return self._get_fixture(
            "run_cmd",
            {
                "status": "ok",
                "driver": "replay",
                "cmd": cmd,
                "stdout": f"[replay] executed: {cmd}",
                "stderr": "",
                "exit_code": 0,
                "replayed": True,
            },
        )

    def fetch_logs(self) -> Dict[str, Any]:
        self._history.append("fetch_logs")
        return self._get_fixture(
            "logs",
            {
                "status": "ok",
                "driver": "replay",
                "stdout": "[replay] slog2info: system nominal",
                "stderr": "",
                "exit_code": 0,
                "replayed": True,
            },
        )

    def get_crash(self) -> Dict[str, Any]:
        self._history.append("get_crash")
        return self._get_fixture(
            "crash",
            {
                "status": "ok",
                "driver": "replay",
                "crashes": [],
                "stdout": "no_dumps",
                "stderr": "",
                "exit_code": 0,
                "replayed": True,
            },
        )
