"""
Budget parsing (qak-budgets.yaml) and pass/fail verification against TaskProfiles.

Uses PyYAML if installed, otherwise falls back to a pure Python stdlib YAML subset parser.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from .model import TaskProfile


def _parse_scalar(raw: str) -> Any:
    s = raw.strip()
    if not s or s in ("null", "Null", "NULL", "~"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def _strip_inline_comment(line: str) -> str:
    in_single = False
    in_double = False
    for idx, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx]
    return line


def _fallback_yaml_load(text: str) -> Dict[str, Any]:
    """Minimal indentation-based YAML subset parser in pure Python stdlib."""
    lines: List[Tuple[int, str]] = []
    for raw_line in text.splitlines():
        cleaned = _strip_inline_comment(raw_line).rstrip()
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        lines.append((indent, cleaned.strip()))

    if not lines:
        return {}

    def parse_block(idx: int, min_indent: int) -> Tuple[Any, int]:
        if idx >= len(lines):
            return {}, idx
        if lines[idx][1].startswith("- "):
            return parse_list(idx, min_indent)
        return parse_dict(idx, min_indent)

    def parse_list(idx: int, list_indent: int) -> Tuple[List[Any], int]:
        items: List[Any] = []
        while idx < len(lines):
            indent, content = lines[idx]
            if indent < list_indent or not content.startswith("- "):
                break
            rest = content[2:].strip()
            idx += 1
            if not rest:
                val, idx = parse_block(idx, indent + 1)
                items.append(val)
            elif ":" in rest and not rest.startswith(('"', "'")):
                k, v_str = rest.split(":", 1)
                entry: Dict[str, Any] = {}
                k = k.strip()
                v_str = v_str.strip()
                if v_str:
                    entry[k] = _parse_scalar(v_str)
                else:
                    sub, idx = parse_block(idx, indent + 2)
                    entry[k] = sub
                # Consume any sibling keys indented under this list item
                if idx < len(lines) and lines[idx][0] > indent and not lines[idx][1].startswith("- "):
                    more, idx = parse_dict(idx, indent + 1)
                    if isinstance(more, dict):
                        entry.update(more)
                items.append(entry)
            else:
                items.append(_parse_scalar(rest))
        return items, idx

    def parse_dict(idx: int, dict_indent: int) -> Tuple[Dict[str, Any], int]:
        mapping: Dict[str, Any] = {}
        while idx < len(lines):
            indent, content = lines[idx]
            if indent < dict_indent or content.startswith("- "):
                break
            if ":" not in content:
                idx += 1
                continue
            k, v_str = content.split(":", 1)
            k = k.strip().strip('"').strip("'")
            v_str = v_str.strip()
            idx += 1
            if v_str:
                mapping[k] = _parse_scalar(v_str)
            else:
                if idx < len(lines) and lines[idx][0] > indent:
                    val, idx = parse_block(idx, lines[idx][0])
                    mapping[k] = val
                elif idx < len(lines) and lines[idx][0] == indent and lines[idx][1].startswith("- "):
                    val, idx = parse_list(idx, indent)
                    mapping[k] = val
                else:
                    mapping[k] = {}
        return mapping, idx

    root, _ = parse_block(0, lines[0][0])
    return root if isinstance(root, dict) else {"budgets": root}


def parse_budgets_yaml(source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
    """Parse ``qak-budgets.yaml`` from a file path, YAML string, or dict."""
    if isinstance(source, dict):
        return source

    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8", errors="replace")
    else:
        s = str(source)
        if "\n" not in s and len(s) < 512 and Path(s).is_file():
            text = Path(s).read_text(encoding="utf-8", errors="replace")
        else:
            text = s

    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(text)
        return loaded if isinstance(loaded, dict) else {"budgets": loaded or []}
    except ImportError:
        return _fallback_yaml_load(text)


def _extract_budget_rules(cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Normalize supported budget config shapes into (per_task_rules, global_rules)."""
    global_rules = dict(cfg.get("global") or {})
    raw_tasks = cfg.get("budgets") or cfg.get("tasks") or []
    rules: List[Dict[str, Any]] = []

    if isinstance(raw_tasks, list):
        for item in raw_tasks:
            if isinstance(item, dict):
                rules.append(item)
    elif isinstance(raw_tasks, dict):
        for name, spec in raw_tasks.items():
            if isinstance(spec, dict):
                entry = dict(spec)
                entry.setdefault("name", name)
                rules.append(entry)

    return rules, global_rules


def check_budgets(
    tasks: Sequence[TaskProfile],
    budgets: Union[str, Path, Dict[str, Any]],
) -> Dict[str, Any]:
    """Check ``TaskProfile`` metrics against ``qak-budgets.yaml`` thresholds.

    Supported per-task thresholds:
      - ``max_wcet_us``
      - ``max_jitter_us``
      - ``max_utilization``
      - ``max_misses``
      - ``max_p95_us``
      - ``max_p99_us``

    Supported global thresholds (under ``global:``):
      - ``max_total_utilization``
      - ``max_total_misses``
    """
    cfg = parse_budgets_yaml(budgets)
    rules, global_rules = _extract_budget_rules(cfg)

    by_name = {t.name: t for t in tasks}
    by_tid = {t.tid: t for t in tasks}

    checks: List[Dict[str, Any]] = []
    violations: List[Dict[str, Any]] = []

    metric_map = [
        ("max_wcet_us", "wcet_us"),
        ("max_jitter_us", "jitter_us"),
        ("max_utilization", "utilization"),
        ("max_misses", "misses"),
        ("max_p95_us", "p95_us"),
        ("max_p99_us", "p99_us"),
    ]

    for rule in rules:
        target_name = rule.get("name") or rule.get("task")
        target_tid = rule.get("tid")
        profile: Optional[TaskProfile] = None
        if target_name and target_name in by_name:
            profile = by_name[target_name]
        elif target_tid is not None and int(target_tid) in by_tid:
            profile = by_tid[int(target_tid)]

        if profile is None:
            v = {
                "scope": "task",
                "task": target_name or f"tid_{target_tid}",
                "metric": "presence",
                "reason": "Task not found in trace profiles",
            }
            violations.append(v)
            checks.append({**v, "passed": False})
            continue

        for budget_key, attr in metric_map:
            if budget_key not in rule or rule[budget_key] is None:
                continue
            limit = float(rule[budget_key])
            actual = float(getattr(profile, attr))
            passed = actual <= limit
            entry = {
                "scope": "task",
                "task": profile.name,
                "tid": profile.tid,
                "metric": attr,
                "actual": round(actual, 6),
                "limit": round(limit, 6),
                "passed": passed,
            }
            checks.append(entry)
            if not passed:
                violations.append(entry)

    # Global checks
    if "max_total_utilization" in global_rules and global_rules["max_total_utilization"] is not None:
        limit = float(global_rules["max_total_utilization"])
        actual = sum(t.utilization for t in tasks)
        passed = actual <= limit
        entry = {
            "scope": "global",
            "task": "*",
            "metric": "total_utilization",
            "actual": round(actual, 6),
            "limit": round(limit, 6),
            "passed": passed,
        }
        checks.append(entry)
        if not passed:
            violations.append(entry)

    if "max_total_misses" in global_rules and global_rules["max_total_misses"] is not None:
        limit = int(global_rules["max_total_misses"])
        actual = sum(t.misses for t in tasks)
        passed = actual <= limit
        entry = {
            "scope": "global",
            "task": "*",
            "metric": "total_misses",
            "actual": actual,
            "limit": limit,
            "passed": passed,
        }
        checks.append(entry)
        if not passed:
            violations.append(entry)

    passed_count = sum(1 for c in checks if c["passed"])
    return {
        "passed": len(violations) == 0,
        "checks": checks,
        "violations": violations,
        "summary": {
            "total_checks": len(checks),
            "passed_checks": passed_count,
            "failed_checks": len(violations),
        },
    }
