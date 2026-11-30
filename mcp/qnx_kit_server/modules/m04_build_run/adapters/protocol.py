"""
Language adapter protocol for Module M4 (Build/Run).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from typing import Any, Dict, Protocol, runtime_checkable


@runtime_checkable
class LanguageAdapter(Protocol):
    """Protocol implemented by language/toolchain build adapters."""

    def detect(self, project_dir: str) -> bool:
        """Return True if this adapter can build the given project directory."""
        ...

    def build(
        self,
        project_dir: str,
        arch: str = "x86_64",
        mode: str = "debug",
    ) -> Dict[str, Any]:
        """Build the project and return structured build metadata."""
        ...

    def clean(self, project_dir: str) -> Dict[str, Any]:
        """Clean build artifacts in the given project directory."""
        ...
