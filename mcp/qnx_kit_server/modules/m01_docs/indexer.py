"""
QNX Docs Indexer — on-demand fetch and local cache for https://www.qnx.com/developers/docs/8.0/

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.

Fetches pages on first request; caches raw HTML and parsed metadata under
~/.qnx_kit/docs_cache/  with a 7-day TTL.  The raw HTML is never redistributed;
only the in-process parsed data (title, URL, excerpt) is surfaced to callers.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

QNX_DOCS_BASE = "https://www.qnx.com/developers/docs/8.0/"
CACHE_ROOT = Path.home() / ".qnx_kit" / "docs_cache"
CACHE_TTL_SECONDS = 7 * 24 * 3600  # 7 days

# User-agent that identifies the tool without impersonating a browser
_UA = "qnx-agentic-kit/0.1 (qnx-kit MCP; +https://github.com/qnx-agentic-kit)"

# Known QNX 8.0 doc sub-areas (used for area-based search scoping)
DOC_AREAS: dict[str, str] = {
    "neutrino":    "com.qnx.doc.neutrino.sys_arch/",
    "lib_ref":     "com.qnx.doc.neutrino.lib_ref/",
    "utilities":   "com.qnx.doc.neutrino.utilities/",
    "building":    "com.qnx.doc.qnxsdp.prog_guide/",
    "ipc":         "com.qnx.doc.neutrino.prog_guide/",
    "resmgr":      "com.qnx.doc.neutrino.resmgr/",
    "getting_started": "com.qnx.doc.neutrino.getting_started/",
    "makefile":    "com.qnx.doc.neutrino.makefile/",
    "audio":       "com.qnx.doc.neutrino.audio/",
    "networking":  "com.qnx.doc.neutrino.networking/",
}

# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------

def _cache_path(url: str) -> Path:
    """Return a stable filesystem path for a given URL."""
    key = hashlib.sha256(url.encode()).hexdigest()
    return CACHE_ROOT / key[:2] / f"{key}.json"


def _is_fresh(path: Path) -> bool:
    """True if the cache file exists and is younger than CACHE_TTL_SECONDS."""
    if not path.exists():
        return False
    age = time.time() - path.stat().st_mtime
    return age < CACHE_TTL_SECONDS


def _read_cache(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_cache(path: Path, data: dict) -> None:
    import os
    import uuid
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# HTTP fetch (stdlib only — no requests)
# ---------------------------------------------------------------------------

def _http_get(url: str, timeout: int = 15) -> str:
    """Fetch *url* and return body as a str.  Raises urllib.error.URLError on failure."""
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        if status >= 400:
            raise urllib.error.HTTPError(url, status, f"HTTP {status}", resp.headers, None)
        charset = "utf-8"
        ct = resp.headers.get_content_charset()
        if ct:
            charset = ct
        return resp.read().decode(charset, errors="replace")


# ---------------------------------------------------------------------------
# HTML parsing helpers (no external libs)
# ---------------------------------------------------------------------------

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE  = re.compile(r"\s+")


def _strip_tags(html: str) -> str:
    """Very lightweight tag stripper — good enough for excerpt extraction."""
    return _WS_RE.sub(" ", _TAG_RE.sub(" ", html)).strip()


def _extract_title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if m:
        return _strip_tags(m.group(1))
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
    if m:
        return _strip_tags(m.group(1))
    return ""


def _extract_excerpt(html: str, max_chars: int = 400) -> str:
    """Pull the first substantial paragraph of body text using html.parser."""
    from html.parser import HTMLParser

    class _ExcerptParser(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self._skip_depth = 0
            self._in_p = False
            self._cur: list[str] = []
            self.paragraphs: list[str] = []
            self.all_text: list[str] = []

        def handle_starttag(self, tag: str, attrs: list) -> None:
            t = tag.lower()
            if t in ("script", "style", "nav"):
                self._skip_depth += 1
            elif t == "p" and self._skip_depth == 0:
                self._in_p = True
                self._cur = []

        def handle_endtag(self, tag: str) -> None:
            t = tag.lower()
            if t in ("script", "style", "nav") and self._skip_depth > 0:
                self._skip_depth -= 1
            elif t == "p" and self._in_p:
                txt = _WS_RE.sub(" ", "".join(self._cur)).strip()
                if txt:
                    self.paragraphs.append(txt)
                self._in_p = False
                self._cur = []

        def handle_data(self, data: str) -> None:
            if self._skip_depth > 0:
                return
            self.all_text.append(data)
            if self._in_p:
                self._cur.append(data)

    parser = _ExcerptParser()
    parser.feed(html)
    for p in parser.paragraphs:
        if len(p) > 40:
            return p[:max_chars]
    return _WS_RE.sub(" ", " ".join(parser.all_text)).strip()[:max_chars]


def _extract_code_blocks(html: str) -> list[str]:
    """Extract <pre> / <code> blocks — used for signature extraction."""
    blocks = re.findall(r"<pre[^>]*>(.*?)</pre>", html, re.IGNORECASE | re.DOTALL)
    return [_strip_tags(b) for b in blocks]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_page(url: str, *, force_refresh: bool = False) -> dict:
    """
    Fetch a QNX docs page, using the local cache when available.

    Returns a dict:
      {
        "url": str,
        "title": str,
        "html": str,          # raw HTML (in-process only, not redistributed)
        "excerpt": str,
        "code_blocks": list[str],
        "doc_version": "8.0",
        "cached": bool,
        "cache_path": str,
      }

    On network failure when no cache exists:
      {"status": "error", "url": url, "reason": str}
    """
    cpath = _cache_path(url)

    if not force_refresh and _is_fresh(cpath):
        cached = _read_cache(cpath)
        if cached and cached.get("html"):
            cached["cached"] = True
            return cached

    # --- live fetch ---
    try:
        html = _http_get(url)
    except Exception as exc:
        stale = _read_cache(cpath)
        if stale:
            stale["cached"] = True
            stale["stale"] = True
            return stale
        return {"status": "error", "url": url, "reason": str(exc)}

    data = {
        "url":          url,
        "title":        _extract_title(html),
        "html":         html,
        "excerpt":      _extract_excerpt(html),
        "code_blocks":  _extract_code_blocks(html),
        "doc_version":  "8.0",
        "cached":       False,
    }
    _write_cache(cpath, data)
    return data


def build_area_url(area: Optional[str], path: str = "") -> str:
    """Compose a full QNX docs URL from an area key and optional sub-path."""
    base = DOC_AREAS.get(area or "", "") if area else ""
    return urllib.parse.urljoin(QNX_DOCS_BASE, base + path)


def search_index(query: str, area: Optional[str] = None) -> list[dict]:
    """
    Best-effort search of QNX online documentation.

    Strategy:
      1. Attempt to hit the QNX docs search endpoint (GET-based).
      2. Parse results from the returned HTML.
      3. For each hit, fetch the page (cached) to enrich title/excerpt.

    Returns a (possibly empty) list of:
      {"title": str, "url": str, "excerpt": str, "doc_version": "8.0"}
    """
    encoded_query = urllib.parse.quote_plus(query)
    area_prefix = DOC_AREAS.get(area, "") if area else ""

    # QNX docs search URL pattern
    search_url = (
        f"{QNX_DOCS_BASE}search.html"
        f"?query={encoded_query}"
        + (f"&scope={urllib.parse.quote(area_prefix)}" if area_prefix else "")
    )

    page = fetch_page(search_url)
    if page.get("status") == "error":
        return []

    html = page.get("html", "")
    results = _parse_search_results(html, query, area)
    return results


def _parse_search_results(html: str, query: str, area: Optional[str]) -> list[dict]:
    """
    Parse search result links from a QNX docs search result page.
    Falls back to a heuristic link scan when no structured result list is found.
    """
    results: list[dict] = []
    area_prefix = DOC_AREAS.get(area, "") if area else ""

    # Try to find result items in <li> or <div class="result*"> patterns
    result_blocks = re.findall(
        r'<(?:li|div)[^>]*class="[^"]*result[^"]*"[^>]*>(.*?)</(?:li|div)>',
        html, re.IGNORECASE | re.DOTALL
    )

    if not result_blocks:
        # Fallback: gather all <a href> links that look like doc pages
        result_blocks = re.findall(
            r'<a[^>]+href="([^"]+com\.qnx[^"]*)"[^>]*>(.*?)</a>',
            html, re.IGNORECASE | re.DOTALL
        )
        for href, link_text in result_blocks:
            if area_prefix and area_prefix not in href:
                continue
            full_url = urllib.parse.urljoin(QNX_DOCS_BASE, href)
            results.append({
                "title":       _strip_tags(link_text) or href,
                "url":         full_url,
                "excerpt":     "",
                "doc_version": "8.0",
            })
        return results[:10]

    for block in result_blocks:
        link_m = re.search(r'href="([^"]+)"', block, re.IGNORECASE)
        if not link_m:
            continue
        href = link_m.group(1)
        if area_prefix and area_prefix not in href:
            continue
        full_url = urllib.parse.urljoin(QNX_DOCS_BASE, href)
        title_m = re.search(r"<(?:a|h\d)[^>]*>(.*?)</(?:a|h\d)>", block,
                             re.IGNORECASE | re.DOTALL)
        title   = _strip_tags(title_m.group(1)) if title_m else href
        excerpt = _strip_tags(
            re.sub(r"<(?:a|h\d)[^>]*>.*?</(?:a|h\d)>", "", block,
                   flags=re.IGNORECASE | re.DOTALL)
        )[:300]
        results.append({
            "title":       title,
            "url":         full_url,
            "excerpt":     excerpt,
            "doc_version": "8.0",
        })

    return results[:10]


def invalidate_cache(url: str) -> bool:
    """Delete the cached entry for *url*.  Returns True if something was deleted."""
    cpath = _cache_path(url)
    if cpath.exists():
        cpath.unlink()
        return True
    return False


def cache_stats() -> dict:
    """Return basic stats about the local cache directory."""
    if not CACHE_ROOT.exists():
        return {"entries": 0, "size_bytes": 0, "cache_root": str(CACHE_ROOT)}
    files = list(CACHE_ROOT.rglob("*.json"))
    total = sum(f.stat().st_size for f in files)
    return {
        "entries":    len(files),
        "size_bytes": total,
        "cache_root": str(CACHE_ROOT),
        "ttl_days":   CACHE_TTL_SECONDS // 86400,
    }
