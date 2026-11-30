"""
Experimental ablation conditions (C0-C5) for QNX-Bench.

Conditions:
  - C0: bare (no MCP tools, no skills, no hooks)
  - C1: docs-only (M1 docs grounding only)
  - C2: lint-only (M3 RT lint engine only)
  - C3: full-kit-no-hooks (all MCP modules + skills, hooks disabled)
  - C4: full-kit (all MCP modules + skills + standard hooks)
  - C5: full-kit-strict (all MCP modules + skills + strict Tollgate/CI hooks)

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class ConditionSpec:
    code: str
    name: str
    description: str
    mcp_modules: Tuple[str, ...]
    skills_enabled: bool
    hooks_enabled: bool
    strict_policy: bool

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


CONDITIONS: Dict[str, ConditionSpec] = {
    "C0": ConditionSpec(
        code="C0",
        name="bare",
        description="Baseline agent with no QNX MCP tools, no skills, and no hooks.",
        mcp_modules=(),
        skills_enabled=False,
        hooks_enabled=False,
        strict_policy=False,
    ),
    "C1": ConditionSpec(
        code="C1",
        name="docs-only",
        description="Agent with M1 Docs Grounding only.",
        mcp_modules=("m01_docs",),
        skills_enabled=False,
        hooks_enabled=False,
        strict_policy=False,
    ),
    "C2": ConditionSpec(
        code="C2",
        name="lint-only",
        description="Agent with M3 RT Lint Engine only.",
        mcp_modules=("m03_lint",),
        skills_enabled=False,
        hooks_enabled=False,
        strict_policy=False,
    ),
    "C3": ConditionSpec(
        code="C3",
        name="full-kit-no-hooks",
        description="All MCP modules and QNX skills enabled, without lifecycle hooks.",
        mcp_modules=("m01_docs", "m03_lint", "m04_build_run", "m05_evidence", "m06_introspect", "m07_ports", "m11_assurance"),
        skills_enabled=True,
        hooks_enabled=False,
        strict_policy=False,
    ),
    "C4": ConditionSpec(
        code="C4",
        name="full-kit",
        description="Full qnx-agentic-kit stack: all MCP modules, skills, and standard hooks.",
        mcp_modules=("m01_docs", "m03_lint", "m04_build_run", "m05_evidence", "m06_introspect", "m07_ports", "m11_assurance"),
        skills_enabled=True,
        hooks_enabled=True,
        strict_policy=False,
    ),
    "C5": ConditionSpec(
        code="C5",
        name="full-kit-strict",
        description="Full qnx-agentic-kit stack with strict Tollgate enforcement and zero-lint-tolerance.",
        mcp_modules=("m01_docs", "m03_lint", "m04_build_run", "m05_evidence", "m06_introspect", "m07_ports", "m11_assurance"),
        skills_enabled=True,
        hooks_enabled=True,
        strict_policy=True,
    ),
}

_NAME_TO_CODE: Dict[str, str] = {spec.name: code for code, spec in CONDITIONS.items()}


def get_condition(key: str) -> ConditionSpec:
    """Resolve a condition by code (C0..C5) or slug name (e.g. 'full-kit')."""
    k = key.strip()
    upper = k.upper()
    if upper in CONDITIONS:
        return CONDITIONS[upper]
    lower = k.lower()
    if lower in _NAME_TO_CODE:
        return CONDITIONS[_NAME_TO_CODE[lower]]
    raise KeyError(f"Unknown QNX-Bench condition: {key!r}")


def list_conditions() -> List[ConditionSpec]:
    """Return all experimental conditions ordered C0..C5."""
    return [CONDITIONS[c] for c in sorted(CONDITIONS.keys())]
