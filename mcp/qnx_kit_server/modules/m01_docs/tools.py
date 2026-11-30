"""
QNX Docs Grounding — MCP tool handler functions for Module M1.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

All functions return plain dicts and NEVER raise on "not found"; they return
  {"status": "not_found", "query": <input>}
instead.  Network failures surface as {"status": "error", ...}.

Tool functions (not yet registered with server.py — registration is a separate step):
  - qnx_docs_search
  - qnx_api_lookup
  - qnx_docs_fetch
  - qnx_explain_error
  - qnx_utility_usage
"""

from __future__ import annotations

import re
import subprocess
import urllib.parse
from typing import Optional

from . import indexer

# ---------------------------------------------------------------------------
# Known static knowledge: QNX 8.0 API symbol table
# (Used as first-pass lookup before hitting the network; avoids unnecessary
#  fetches for well-known symbols.)
# ---------------------------------------------------------------------------

_API_DB: dict[str, dict] = {
    "MsgSend": {
        "header": "sys/neutrino.h",
        "signature": "int MsgSend(int coid, const void *smsg, int sbytes, void *rmsg, int rbytes);",
        "semantics": (
            "Send a message to a channel and block until a reply is received. "
            "Atomically transfers smsg to the server, which must call MsgReply/MsgError "
            "to unblock the caller."
        ),
        "thread_safety": "Safe — each thread has its own send-receive-reply state.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["MsgReceive", "MsgReply", "MsgError", "MsgSendnc"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgsend.html",
    },
    "MsgReceive": {
        "header": "sys/neutrino.h",
        "signature": "int MsgReceive(int chid, void *msg, int bytes, struct _msg_info *info);",
        "semantics": (
            "Wait for a message on channel chid. Returns a receive ID (rcvid) that "
            "must be passed to MsgReply or MsgError."
        ),
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["MsgSend", "MsgReply", "MsgError", "MsgReceivePulse"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgreceive.html",
    },
    "MsgReply": {
        "header": "sys/neutrino.h",
        "signature": "int MsgReply(int rcvid, int status, const void *msg, int size);",
        "semantics": "Reply to a received message, unblocking the sender.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["MsgSend", "MsgReceive", "MsgError"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgreply.html",
    },
    "MsgError": {
        "header": "sys/neutrino.h",
        "signature": "int MsgError(int rcvid, int err);",
        "semantics": "Reply to a received message with an error, setting errno on the sender side.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["MsgSend", "MsgReceive", "MsgReply"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/msgerror.html",
    },
    "ConnectAttach": {
        "header": "sys/neutrino.h",
        "signature": "int ConnectAttach(uint32_t nd, pid_t pid, int chid, unsigned index, int flags);",
        "semantics": (
            "Create a connection to a channel (chid) in process pid.  Returns a "
            "connection descriptor (coid) for use with MsgSend."
        ),
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["ConnectDetach", "ChannelCreate", "MsgSend"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/connectattach.html",
    },
    "ConnectDetach": {
        "header": "sys/neutrino.h",
        "signature": "int ConnectDetach(int coid);",
        "semantics": "Destroy a connection descriptor previously created by ConnectAttach.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["ConnectAttach"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/connectdetach.html",
    },
    "ChannelCreate": {
        "header": "sys/neutrino.h",
        "signature": "int ChannelCreate(unsigned flags);",
        "semantics": (
            "Create a channel for receiving messages.  Returns a channel ID (chid) "
            "or -1 on failure."
        ),
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["ChannelDestroy", "ConnectAttach", "MsgReceive"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/channelcreate.html",
    },
    "ChannelDestroy": {
        "header": "sys/neutrino.h",
        "signature": "int ChannelDestroy(int chid);",
        "semantics": "Destroy a channel and unblock any threads waiting on it.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["ChannelCreate"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/channeldestroy.html",
    },
    "name_open": {
        "header": "sys/iofunc.h, sys/dispatch.h",
        "signature": "int name_open(const char *name, int flags);",
        "semantics": (
            "Open a registered name in the pathname space; returns a coid (connection "
            "descriptor) for the named service.  Returns -1 and sets errno on failure "
            "(e.g. ENOENT if the name is not registered, EACCES if permissions deny)."
        ),
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["name_close", "name_attach", "ConnectAttach"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_open.html",
    },
    "name_attach": {
        "header": "sys/iofunc.h, sys/dispatch.h",
        "signature": "name_attach_t *name_attach(dispatch_t *dpp, const char *path, unsigned flags);",
        "semantics": "Register a name in the pathname space; returns a name_attach_t handle or NULL.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["name_detach", "name_open"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_attach.html",
    },
    "name_close": {
        "header": "sys/iofunc.h, sys/dispatch.h",
        "signature": "int name_close(int coid);",
        "semantics": "Close a connection opened with name_open.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["name_open"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/n/name_close.html",
    },
    "TimerCreate": {
        "header": "time.h",
        # TIMING_CAVEAT: QEMU timing is relative only
        "signature": "int TimerCreate(clockid_t id, struct sigevent *event);",
        "semantics": (
            "Create a POSIX per-process timer.  id is typically CLOCK_REALTIME or "
            "CLOCK_MONOTONIC.  event specifies the notification on expiry."
            # TIMING_CAVEAT: QEMU timing is relative only
        ),
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["TimerSettime", "TimerDelete", "TimerInfo"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timercreate.html",
    },
    "TimerSettime": {
        "header": "time.h",
        # TIMING_CAVEAT: QEMU timing is relative only
        "signature": "int TimerSettime(timer_t timerid, int flags, const struct itimerspec *itime, struct itimerspec *otime);",
        "semantics": "Arm or disarm a timer created with TimerCreate.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["TimerCreate", "TimerDelete"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timersettime.html",
    },
    "pulse_attach": {
        "header": "sys/dispatch.h",
        "signature": "int pulse_attach(dispatch_t *dpp, int flags, int code, void (*func)(message_context_t *ctp, int code, unsigned flags, void *handle), void *handle);",
        "semantics": "Attach a handler for a pulse code on a dispatch handle.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["MsgSendPulse", "pulse_detach"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/p/pulse_attach.html",
    },
    "ThreadCreate": {
        "header": "sys/neutrino.h",
        "signature": "int ThreadCreate(pid_t pid, void *(*func)(void *), void *arg, const struct _thread_attr *attr);",
        "semantics": "Low-level QNX thread creation; prefer pthread_create in application code.",
        "thread_safety": "Safe.",
        "async_safety":  "Not async-signal-safe.",
        "related_calls": ["pthread_create", "ThreadDestroy"],
        "source_url":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/threadcreate.html",
    },
}

# ---------------------------------------------------------------------------
# errno / signal explanation table (QNX 8.0 specific)
# ---------------------------------------------------------------------------

_ERRNO_DB: dict[str, dict] = {
    "ESRCH": {
        "meaning":          "No such process.",
        "qnx_causes":       "Process or thread ID no longer exists; often seen after a process crash in IPC.",
        "next_step":        "Check /proc/<pid> exists; verify the target process hasn't exited before the send.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "ENOENT": {
        "meaning":          "No such file or directory (or name not registered).",
        "qnx_causes":       "name_open() target not yet registered; path missing in pathname space.",
        "next_step":        "Verify the server called name_attach() before the client calls name_open().",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "EBADF": {
        "meaning":          "Bad file descriptor.",
        "qnx_causes":       "Using a closed or invalid connection descriptor (coid/fd).",
        "next_step":        "Confirm ConnectAttach/open succeeded (retval != -1) before using the descriptor.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "EAGAIN": {
        "meaning":          "Resource temporarily unavailable; try again.",
        "qnx_causes":       "Pulse queue full; O_NONBLOCK fd operation would block; thread pool exhausted.",
        "next_step":        "Back off and retry, or increase thread pool size in dispatch_block().",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "ENOMEM": {
        "meaning":          "Not enough memory.",
        "qnx_causes":       "Process or kernel heap exhausted; sysram limit reached on QEMU target.",
        "next_step":        "Check /proc/<pid>/maps or use the QNX Memory Analysis tool.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "ETIMEDOUT": {
        "meaning":          "Operation timed out.",
        # TIMING_CAVEAT: QEMU timing is relative only
        "qnx_causes":       (
            "MsgSend() blocked longer than the timeout set via TimerTimeout(); "
            "QEMU may exaggerate timing — TIMING_CAVEAT: QEMU timing is relative only."
        ),
        "next_step":        "Increase timeout threshold when running under QEMU; verify server is not deadlocked.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "EPERM": {
        "meaning":          "Operation not permitted.",
        "qnx_causes":       "Insufficient privilege (procnto abilities); trying to set scheduling priority without PROCMGR_AID_PRIORITY.",
        "next_step":        "Check process abilities with procnto; use procmgr_ability() to request the needed ability.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "EACCES": {
        "meaning":          "Permission denied.",
        "qnx_causes":       "Pathname space ACL denied access; opening a resource manager path without rights.",
        "next_step":        "Check the mount-point permissions; run as a user with appropriate credentials.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "EDEADLK": {
        "meaning":          "Resource deadlock avoided.",
        "qnx_causes":       "Mutex deadlock detected by kernel; circular MsgSend dependency between processes.",
        "next_step":        "Use lock ordering discipline; run under QNX System Profiler to trace the deadlock.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/e/errno.html",
    },
    "SIGFPE": {
        "meaning":          "Floating-point exception (arithmetic error).",
        "qnx_causes":       "Division by zero; FPU exception in hard-float code on ARM/x86 target.",
        "next_step":        "Attach QNX debugger (pdebug); examine the faulting instruction with the backtrace.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/signal.html",
    },
    "SIGSEGV": {
        "meaning":          "Segmentation fault — invalid memory access.",
        "qnx_causes":       "NULL pointer dereference; stack overflow; writing to read-only mapped region.",
        "next_step":        "Use pdebug + GDB; check /proc/<pid>/maps; enable guard pages.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/signal.html",
    },
    "SIGBUS": {
        "meaning":          "Bus error — hardware fault or alignment error.",
        "qnx_causes":       "Unaligned memory access on strict-alignment ISA; MMIO region access fault.",
        "next_step":        "Check pointer alignment requirements; inspect hardware register map.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/signal.html",
    },
    "SIGKILL": {
        "meaning":          "Process killed unconditionally.",
        "qnx_causes":       "OOM killer; explicit kill -9; slay command; resource limit exceeded.",
        "next_step":        "Check system log (slogger2); inspect memory and CPU limits.",
        "source_url":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/signal.html",
    },
}

# ---------------------------------------------------------------------------
# Utility page URL table
# ---------------------------------------------------------------------------

_UTILITY_URLS: dict[str, str] = {
    "pidin":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/p/pidin.html",
    "slay":     "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slay.html",
    "slogger2": "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slogger2.html",
    "slog2info":"https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slog2info.html",
    "tracelogger": "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/t/tracelogger.html",
    "qconn":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/q/qconn.html",
    "pdebug":   "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/p/pdebug.html",
    "ifconfig": "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/i/ifconfig.html",
    "io-pkt":   "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/i/io-pkt.html",
    "mq":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mq.html",
    "devc-pty": "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/d/devc-pty.html",
    "use":      "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/u/use.html",
    "mount":    "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mount.html",
    "umount":   "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/u/umount.html",
    "on":       "https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/o/on.html",
}


# ---------------------------------------------------------------------------
# Helper: trim HTML page to relevant sections
# ---------------------------------------------------------------------------

def _trim_doc_page(html: str, url: str) -> dict:
    """
    Extract the most useful structured content from a QNX library reference page.
    Returns a dict with keys: signature, params, return_values, errors, notes, source_url.
    """
    text = indexer._strip_tags(html)
    code_blocks = indexer._extract_code_blocks(html)

    def _section(heading: str) -> str:
        pattern = rf"{re.escape(heading)}\s*[:\-]?\s*(.*?)(?=\n[A-Z][A-Za-z ]+[:\-]|\Z)"
        m = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip()[:600] if m else ""

    signature = code_blocks[0] if code_blocks else _section("Synopsis")
    params     = _section("Arguments") or _section("Parameters")
    returns    = _section("Return") or _section("Returns")
    errors     = _section("Errors") or _section("Error")
    notes      = _section("Notes") or _section("Description")

    return {
        "signature":     signature,
        "params":        params,
        "return_values": returns,
        "errors":        errors,
        "notes":         notes[:600],
        "source_url":    url,
    }


# ---------------------------------------------------------------------------
# Public tool functions
# ---------------------------------------------------------------------------

def qnx_docs_search(query: str, area: Optional[str] = None) -> dict:
    """
    Search QNX 8.0 documentation titles and excerpts.

    Args:
        query: free-text search query.
        area:  optional area key (see indexer.DOC_AREAS) to narrow search scope.

    Returns:
        {
          "status": "ok",
          "results": [{"title", "url", "excerpt", "doc_version"}, ...],
          "query": query,
          "area": area,
        }
        or {"status": "not_found", "query": query, "area": area}
        or {"status": "error", "query": query, "reason": str}
    """
    if not query or not query.strip():
        return {"status": "not_found", "query": query, "area": area,
                "reason": "empty query"}

    results = indexer.search_index(query.strip(), area)

    if not results:
        return {"status": "not_found", "query": query, "area": area}

    return {
        "status":  "ok",
        "results": results,
        "query":   query,
        "area":    area,
    }


def qnx_api_lookup(symbol: str) -> dict:
    """
    Look up a QNX 8.0 API symbol and return its full reference entry.

    Args:
        symbol: exact function or macro name, e.g. "MsgSend", "name_open".

    Returns:
        {
          "status": "ok",
          "symbol": symbol,
          "header": str,
          "signature": str,
          "semantics": str,
          "thread_safety": str,
          "async_safety": str,
          "related_calls": list[str],
          "source_url": str,
        }
        or {"status": "not_found", "query": symbol}
    """
    if not symbol:
        return {"status": "not_found", "query": symbol}

    sym = symbol.strip()

    # 1. Static DB first
    if sym in _API_DB:
        entry = dict(_API_DB[sym])
        entry["status"] = "ok"
        entry["symbol"] = sym
        return entry

    # 2. Case-insensitive match in static DB
    lower = sym.lower()
    for key, entry in _API_DB.items():
        if key.lower() == lower:
            result = dict(entry)
            result["status"] = "ok"
            result["symbol"] = key
            return result

    # 3. Try fetching from live docs — common lib_ref URL pattern
    for area in ("lib_ref", "neutrino"):
        path = f"topic/{sym[0].lower()}/{sym.lower()}.html"
        url  = indexer.build_area_url(area, path)
        page = indexer.fetch_page(url)
        title_l = str(page.get("title", "")).lower()
        is_404 = "404" in title_l or "not found" in title_l or "page not found" in title_l
        if page.get("status") != "error" and page.get("title") and not is_404:
            trimmed = _trim_doc_page(page.get("html", ""), url)
            return {
                "status":        "ok",
                "symbol":        sym,
                "header":        "",   # not reliably parseable from search
                "signature":     trimmed["signature"],
                "semantics":     trimmed["notes"],
                "thread_safety": "",
                "async_safety":  "",
                "related_calls": [],
                "source_url":    url,
            }

    return {"status": "not_found", "query": sym}


def qnx_docs_fetch(url: str) -> dict:
    """
    Fetch a QNX docs page and return its trimmed structured content.

    Args:
        url: fully-qualified https://www.qnx.com/developers/docs/... URL.

    Returns:
        {
          "status": "ok",
          "url": str,
          "title": str,
          "signature": str,
          "params": str,
          "return_values": str,
          "errors": str,
          "notes": str,
          "source_url": str,
          "doc_version": "8.0",
          "cached": bool,
        }
        or {"status": "not_found", "query": url}
        or {"status": "error", "query": url, "reason": str}
    """
    if not url or not url.strip():
        return {"status": "not_found", "query": url}

    url = url.strip()

    # Basic domain guard — only fetch from qnx.com
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not (host == "qnx.com" or host.endswith(".qnx.com")):
        return {
            "status": "error",
            "query":  url,
            "reason": "Only qnx.com documentation URLs are supported.",
        }

    page = indexer.fetch_page(url)

    if page.get("status") == "error":
        return {"status": "error", "query": url, "reason": page.get("reason", "fetch failed")}

    if not page.get("html"):
        return {"status": "not_found", "query": url}

    trimmed = _trim_doc_page(page["html"], url)
    trimmed.update({
        "status":      "ok",
        "url":         url,
        "title":       page.get("title", ""),
        "doc_version": page.get("doc_version", "8.0"),
        "cached":      page.get("cached", False),
    })
    return trimmed


def qnx_explain_error(errno_or_signal_or_log: str) -> dict:
    """
    Explain a QNX errno, signal name, or slog2 log snippet.

    Args:
        errno_or_signal_or_log: e.g. "ENOENT", "SIGSEGV", "ETIMEDOUT",
                                 or a raw log line like "MsgSend failed: ESRCH".

    Returns:
        {
          "status": "ok",
          "token": str,            # normalised token that matched
          "meaning": str,
          "qnx_causes": str,
          "next_step": str,
          "source_url": str,
        }
        or {"status": "not_found", "query": str}
    """
    if not errno_or_signal_or_log:
        return {"status": "not_found", "query": errno_or_signal_or_log}

    raw = errno_or_signal_or_log.strip()

    # 1. Direct lookup
    for token in [raw, raw.upper()]:
        if token in _ERRNO_DB:
            entry = dict(_ERRNO_DB[token])
            entry["status"] = "ok"
            entry["token"]  = token
            return entry

    # 2. Scan log line for known tokens on whole-word boundaries
    import re
    raw_up = raw.upper()
    tokens_found = [t for t in _ERRNO_DB if re.search(rf"\b{re.escape(t)}\b", raw_up)]
    if tokens_found:
        token = tokens_found[0]
        entry = dict(_ERRNO_DB[token])
        entry["status"] = "ok"
        entry["token"]  = token
        entry["context_line"] = raw
        return entry

    # 3. Try fetching errno page from live docs and verify token actually appears in text
    candidate_url = (
        "https://www.qnx.com/developers/docs/8.0/"
        "com.qnx.doc.neutrino.lib_ref/topic/e/errno.html"
    )
    page = indexer.fetch_page(candidate_url)
    page_text = (page.get("html", "") + "\n" + page.get("excerpt", "")).upper()
    if page.get("status") != "error" and re.search(rf"\b{re.escape(raw_up)}\b", page_text):
        return {
            "status":     "ok",
            "token":      raw,
            "meaning":    f"See QNX errno reference for '{raw}'.",
            "qnx_causes": "Refer to source_url for QNX-specific semantics.",
            "next_step":  "Search the errno reference page for the specific code.",
            "source_url": candidate_url,
        }

    return {"status": "not_found", "query": raw}


def qnx_utility_usage(name: str) -> dict:
    """
    Return usage information for a QNX utility.

    Strategy:
      1. Run `use <name>` on the host (works if QNX SDP is installed and $PATH is set).
      2. Fall back to fetching the utility's doc page from qnx.com.

    Args:
        name: utility name, e.g. "pidin", "slogger2", "tracelogger".

    Returns:
        {
          "status": "ok",
          "utility": str,
          "usage": str,
          "source": "use_command" | "doc_page",
          "source_url": str | None,
        }
        or {"status": "not_found", "query": str}
        or {"status": "error", "query": str, "reason": str}
    """
    if not name or not name.strip():
        return {"status": "not_found", "query": name}

    name = name.strip()

    # 1. Try `use <name>` command (QNX SDP must be sourced)
    usage_text = _run_use_command(name)
    if usage_text:
        return {
            "status":     "ok",
            "utility":    name,
            "usage":      usage_text,
            "source":     "use_command",
            "source_url": _UTILITY_URLS.get(name),
        }

    # 2. Fall back to doc page
    doc_url = _UTILITY_URLS.get(name)
    if not doc_url:
        # Construct a guessed URL
        doc_url = (
            f"https://www.qnx.com/developers/docs/8.0/"
            f"com.qnx.doc.neutrino.utilities/topic/{name[0].lower()}/{name.lower()}.html"
        )

    page = indexer.fetch_page(doc_url)
    if page.get("status") == "error":
        return {"status": "not_found", "query": name}

    html   = page.get("html", "")
    trimmed = _trim_doc_page(html, doc_url)
    usage   = trimmed["signature"] or trimmed["notes"] or page.get("excerpt", "")

    if not usage:
        return {"status": "not_found", "query": name}

    return {
        "status":     "ok",
        "utility":    name,
        "usage":      usage,
        "source":     "doc_page",
        "source_url": doc_url,
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _run_use_command(name: str) -> str:
    """
    Attempt to run `use <name>` and return its stdout, or '' on failure.
    Safe: subprocess timeout=5s; ignores CalledProcessError.
    """
    try:
        result = subprocess.run(
            ["use", name],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return ""
        output = (result.stdout or "") + (result.stderr or "")
        return output.strip()
    except Exception:
        return ""
