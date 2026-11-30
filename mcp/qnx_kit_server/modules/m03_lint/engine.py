"""
Real-Time Lint Engine for QNX 8.0 C/C++ source code.

Performs static analysis using regex + text pattern matching (Python stdlib only).
No tree-sitter, no clang, no external dependencies.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import importlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"


@dataclass
class LintFinding:
    rule_id: str
    severity: str
    line_no: int
    col_no: int
    message: str
    explanation: str
    docs_link: str
    suppressed: bool = False


# ---------------------------------------------------------------------------
# Suppression helpers
# ---------------------------------------------------------------------------

_SUPPRESS_RE = re.compile(
    r"//\s*rt-suppress\s*:\s*(R\d+(?:\s*,\s*R\d+)*)",
    re.IGNORECASE,
)


def _build_suppression_set(source_code: str) -> dict[int, set[str]]:
    """Return mapping {line_no -> set of suppressed rule IDs}.

    A suppression comment on line N suppresses findings on line N and N+1
    (same line or immediately-following line convention).
    """
    suppressed: dict[int, set[str]] = {}
    for lineno, line in enumerate(source_code.splitlines(), start=1):
        m = _SUPPRESS_RE.search(line)
        if m:
            rules = {r.strip().upper() for r in m.group(1).split(",")}
            for target in (lineno, lineno + 1):
                suppressed.setdefault(target, set()).update(rules)
    return suppressed


# ---------------------------------------------------------------------------
# Rule registry
# ---------------------------------------------------------------------------

_RULE_MODULES = [
    "r01_chf_fixed_priority",
    "r02_prio_none_mutex",
    "r03_alloc_hot_path",
    "r04_msgsend_no_timeout",
    "r05_sleep_periodic",
    "r06_unchecked_return",
    "r07_pthread_no_sched",
    "r08_no_mlockall",
    "r09_io_hot_path",
]

_RULES_PKG = f"{__package__}.rules"


def _load_rules() -> list:
    rules = []
    for mod_name in _RULE_MODULES:
        try:
            mod = importlib.import_module(f"{_RULES_PKG}.{mod_name}")
            rules.append(mod)
        except ImportError as exc:
            # Non-fatal: report missing rule module but continue
            import warnings
            warnings.warn(f"[m03_lint] Could not load rule {mod_name}: {exc}")
    return rules


# ---------------------------------------------------------------------------
# LintEngine
# ---------------------------------------------------------------------------


class LintEngine:
    """Runs all RT lint rules against QNX 8.0 C/C++ source code."""

    def __init__(self) -> None:
        self._rules = _load_rules()

    def run(self, source_code: str, filename: str = "") -> List[LintFinding]:
        """Analyse *source_code* and return a list of :class:`LintFinding`.

        Findings are sorted by ``line_no`` ascending.  Suppressed findings
        are included in the list but have ``suppressed=True``.

        Args:
            source_code: Full text of the C/C++ file to analyse.
            filename:    Optional file path (used for context in messages).

        Returns:
            List of :class:`LintFinding`, sorted by line_no.
        """
        suppressed_map = _build_suppression_set(source_code)
        findings: List[LintFinding] = []

        for rule_mod in self._rules:
            try:
                raw_findings: list[dict] = rule_mod.check(source_code, filename)
            except Exception as exc:  # noqa: BLE001
                import warnings
                warnings.warn(
                    f"[m03_lint] Rule {getattr(rule_mod, 'RULE_ID', rule_mod.__name__)} "
                    f"raised during check: {exc}"
                )
                continue

            for fd in raw_findings:
                rule_id: str = fd.get("rule_id", "UNKNOWN")
                line_no: int = fd.get("line_no", 0)
                col_no: int = fd.get("col_no", 0)
                is_suppressed = rule_id.upper() in suppressed_map.get(line_no, set())

                findings.append(
                    LintFinding(
                        rule_id=rule_id,
                        severity=fd.get("severity", SEVERITY_WARNING),
                        line_no=line_no,
                        col_no=col_no,
                        message=fd.get("message", ""),
                        explanation=fd.get("explanation", ""),
                        docs_link=fd.get("docs_link", ""),
                        suppressed=is_suppressed,
                    )
                )

        findings.sort(key=lambda f: (f.line_no, f.col_no))
        return findings
