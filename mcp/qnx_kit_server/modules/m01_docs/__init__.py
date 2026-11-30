"""
Module M1 — QNX Docs Grounding.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

Exports the five MCP tool handler functions for documentation search,
API lookup, page fetching, error explanation, and utility usage.
"""

from .tools import (
    qnx_api_lookup,
    qnx_docs_fetch,
    qnx_docs_search,
    qnx_explain_error,
    qnx_utility_usage,
)

__all__ = [
    "qnx_docs_search",
    "qnx_api_lookup",
    "qnx_docs_fetch",
    "qnx_explain_error",
    "qnx_utility_usage",
]
