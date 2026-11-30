"""Secret and PII redactor for logs and evidence bundles (`qak scrub`).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    (
        "private_key",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
        "[REDACTED:PRIVATE_KEY]",
    ),
    (
        "aws_access_key",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "[REDACTED:AWS_KEY]",
    ),
    (
        "bearer_token",
        re.compile(r"(?i)(Authorization\s*:\s*Bearer\s+)[A-Za-z0-9._\-+/=]+"),
        r"\1[REDACTED:TOKEN]",
    ),
    (
        "url_credentials",
        re.compile(r"(https?://)([^:\s/@]+):([^@\s/]+)@"),
        r"\1[REDACTED:USER]:[REDACTED:PASS]@",
    ),
    (
        "prefixed_token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr|xoxb|xoxp|sk)-[A-Za-z0-9_\-]{12,}\b"),
        "[REDACTED:TOKEN]",
    ),
    (
        "kv_secret",
        re.compile(
            r"(?i)\b(api[_-]?key|secret|password|passwd|pwd|token|auth[_-]?token)"
            r"(\s*[=:]\s*)([\"']?)([^\s\"';,]{4,})\3"
        ),
        r"\1\2\3[REDACTED:SECRET]\3",
    ),
]

_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IPV4_PATTERN = re.compile(
    r"\b(?!127\.0\.0\.1\b)(?!0\.0\.0\.0\b)(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}"
    r"(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
)


def scrub_text(
    text: str,
    redact_emails: bool = True,
    redact_ips: bool = False,
) -> Tuple[str, Dict[str, int]]:
    """Redact secrets and PII from text, returning (scrubbed_text, counts)."""
    counts: Dict[str, int] = {}
    out = text
    for name, pattern, repl in _PATTERNS:
        out, n = pattern.subn(repl, out)
        if n:
            counts[name] = counts.get(name, 0) + n

    if redact_emails:
        out, n = _EMAIL_PATTERN.subn("[REDACTED:EMAIL]", out)
        if n:
            counts["email"] = n

    if redact_ips:
        out, n = _IPV4_PATTERN.subn("[REDACTED:IP]", out)
        if n:
            counts["ipv4"] = n

    return out, counts


def scrub_file(
    input_path: Path,
    output_path: Optional[Path] = None,
    in_place: bool = False,
    redact_emails: bool = True,
    redact_ips: bool = False,
) -> Dict[str, int]:
    """Scrub a text/log file and optionally write to output_path or in-place."""
    raw = input_path.read_text(encoding="utf-8", errors="replace")
    cleaned, counts = scrub_text(raw, redact_emails=redact_emails, redact_ips=redact_ips)
    dest = input_path if in_place else output_path
    if dest is not None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(cleaned, encoding="utf-8")
    return counts


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for `qak scrub`."""
    parser = argparse.ArgumentParser(
        prog="qak scrub",
        description="Redact secrets and PII from logs, text, or files.",
    )
    parser.add_argument("path", nargs="?", type=Path, default=None, help="Input file path (reads stdin if omitted)")
    parser.add_argument("--text", default=None, help="Inline text to scrub")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Write scrubbed output to file")
    parser.add_argument("--in-place", action="store_true", help="Modify input file in-place")
    parser.add_argument("--keep-emails", action="store_true", help="Do not redact email addresses")
    parser.add_argument("--redact-ips", action="store_true", help="Redact non-loopback IPv4 addresses")
    parser.add_argument("--json", action="store_true", help="Output JSON with text and redaction counts")

    args = parser.parse_args(argv)
    redact_emails = not args.keep_emails

    if args.text is not None:
        raw = args.text
    elif args.path is not None:
        if not args.path.is_file():
            print(f"Error: File not found: {args.path}", file=sys.stderr)
            return 1
        raw = args.path.read_text(encoding="utf-8", errors="replace")
    else:
        raw = sys.stdin.read()

    cleaned, counts = scrub_text(
        raw,
        redact_emails=redact_emails,
        redact_ips=args.redact_ips,
    )

    if args.in_place and args.path is not None:
        args.path.write_text(cleaned, encoding="utf-8")
    elif args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(cleaned, encoding="utf-8")

    if args.json:
        print(
            json.dumps(
                {
                    "status": "ok",
                    "redactions": counts,
                    "total_redacted": sum(counts.values()),
                    "text": cleaned,
                },
                indent=2,
            )
        )
    elif not args.in_place and args.output is None:
        sys.stdout.write(cleaned)
        if cleaned and not cleaned.endswith("\n"):
            sys.stdout.write("\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
