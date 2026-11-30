"""
Abstract base class for QNX target drivers in Module M4 (Build/Run).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict


class TargetDriver(ABC):
    """Abstract interface for managing and interacting with a QNX target."""

    @abstractmethod
    def up(self) -> Dict[str, Any]:
        """Start or connect to the target environment."""

    @abstractmethod
    def down(self) -> Dict[str, Any]:
        """Stop or disconnect from the target environment."""

    @abstractmethod
    def status(self) -> Dict[str, Any]:
        """Return current target status metadata."""

    @abstractmethod
    def deploy(self, local_path: str, remote_path: str) -> Dict[str, Any]:
        """Copy a local artifact to the target."""

    @abstractmethod
    def run_cmd(self, cmd: str, timeout_s: int = 30) -> Dict[str, Any]:
        """Execute a command on the target and return structured output."""

    @abstractmethod
    def fetch_logs(self) -> Dict[str, Any]:
        """Fetch system/application logs from the target."""

    @abstractmethod
    def get_crash(self) -> Dict[str, Any]:
        """Retrieve crash/core dump information from the target."""
