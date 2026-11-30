"""
MCP tool handlers for Module M12 (QNX MCP Server Quality & Self-Audit).

Provides:
  - qnx_mcp_health
  - qnx_tool_audit

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import importlib
import platform
import sys
from typing import Any, Dict, List

_MODULE_PACKAGES = (
    "mcp.qnx_kit_server.modules.m01_docs",
    "mcp.qnx_kit_server.modules.m02_scaffold",
    "mcp.qnx_kit_server.modules.m03_lint",
    "mcp.qnx_kit_server.modules.m04_build_run",
    "mcp.qnx_kit_server.modules.m05_evidence",
    "mcp.qnx_kit_server.modules.m06_introspect",
    "mcp.qnx_kit_server.modules.m07_ports",
    "mcp.qnx_kit_server.modules.m08_image_sec",
    "mcp.qnx_kit_server.modules.m09_inference",
    "mcp.qnx_kit_server.modules.m10_sim",
    "mcp.qnx_kit_server.modules.m11_assurance",
    "mcp.qnx_kit_server.modules.m12_server_quality",
)


def _module_prefix() -> str:
    pkg = (__package__ or "qnx_kit_server.modules.m12_server_quality").rsplit(".modules.", 1)[0]
    return f"{pkg}.modules"


def _get_server_module() -> Any:
    for mod_name in ("qnx_kit_server.server", "mcp.qnx_kit_server.server", "__main__"):
        mod = sys.modules.get(mod_name)
        if mod is not None and hasattr(mod, "AVAILABLE_TOOLS"):
            return mod
    prefix = (__package__ or "qnx_kit_server.modules.m12_server_quality").rsplit(".modules.", 1)[0]
    return importlib.import_module(f"{prefix}.server")


def qnx_mcp_health() -> Dict[str, Any]:
    """Return MCP server health, Python runtime info, and module readiness."""
    srv = _get_server_module()
    tools = getattr(srv, "AVAILABLE_TOOLS", [])
    handlers = getattr(srv, "_TOOL_HANDLERS", {})
    server_info = getattr(srv, "SERVER_INFO", {"name": "qnx-kit", "version": "unknown"})

    mod_prefix = _module_prefix()
    module_status: Dict[str, bool] = {}
    for pkg in _MODULE_PACKAGES:
        short = pkg.rsplit(".", 1)[-1]
        try:
            importlib.import_module(f"{mod_prefix}.{short}")
            module_status[short] = True
        except Exception:  # noqa: BLE001
            module_status[short] = False

    return {
        "status": "ok" if all(module_status.values()) else "degraded",
        "server": server_info,
        "python_version": platform.python_version(),
        "registered_tools": len(tools),
        "registered_handlers": len(handlers),
        "modules": module_status,
    }


def qnx_tool_audit() -> Dict[str, Any]:
    """Audit all registered MCP tools for handler parity and JSON schema validity."""
    srv = _get_server_module()
    tools: List[Dict[str, Any]] = getattr(srv, "AVAILABLE_TOOLS", [])
    handlers: Dict[str, Any] = getattr(srv, "_TOOL_HANDLERS", {})

    declared_names = [t.get("name", "") for t in tools]
    declared_set = set(declared_names)
    handler_set = set(handlers.keys())

    missing_handlers = sorted(declared_set - handler_set)
    orphan_handlers = sorted(handler_set - declared_set)

    import inspect
    schema_issues: List[str] = []
    seen: set[str] = set()
    for t in tools:
        name = t.get("name", "<unnamed>")
        if name in seen:
            schema_issues.append(f"Duplicate tool declaration: '{name}'.")
        seen.add(name)
        if not t.get("description"):
            schema_issues.append(f"Tool '{name}' missing description.")
        schema = t.get("inputSchema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            schema_issues.append(f"Tool '{name}' has invalid inputSchema.")
            continue
        handler = handlers.get(name)
        if handler is not None:
            sig = inspect.signature(handler)
            has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            props = schema.get("properties", {})
            if not has_var_kw:
                unknown = sorted(set(props.keys()) - set(sig.parameters.keys()))
                if unknown:
                    schema_issues.append(f"Tool '{name}' schema properties not in handler signature: {unknown}")
            for req_key in schema.get("required", []):
                if req_key not in props:
                    schema_issues.append(f"Tool '{name}' required key '{req_key}' missing from properties.")

    passed = not missing_handlers and not orphan_handlers and not schema_issues
    return {
        "status": "ok" if passed else "failed",
        "tool_count": len(tools),
        "handler_count": len(handlers),
        "missing_handlers": missing_handlers,
        "orphan_handlers": orphan_handlers,
        "schema_issues": schema_issues,
        "passed": passed,
    }
