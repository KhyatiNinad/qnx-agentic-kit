#!/usr/bin/env python3
"""
H3: Pre-Shell Hook — blocks destructive shell commands, SDP git-add leaks,
unapproved mkqnximage runs, and unapproved SSH target writes.
Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import shlex
import sys
from pathlib import Path
from typing import Any

try:
    from ._protocol import emit_hook_result, normalize_payload, read_stdin_json
except ImportError:
    from _protocol import emit_hook_result, normalize_payload, read_stdin_json

_REMOTE_WRITE_TOKENS = (
    "rm", "mv", "cp", "dd", "slay", "mkqnximage", "flash", "reboot",
    "shutdown", "chmod", "chown", "tee", "mkdir", "touch", "ln", "install",
    "sed", "python3", "python",
)


def _read_stdin_json() -> dict[str, Any]:
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {"raw": data}
    except json.JSONDecodeError:
        return {"raw": raw}


def _unwrap_tokens(tokens: list[str]) -> list[list[str]]:
    """Expand shell wrappers (sudo, env, sh -c, bash -c) into token lists."""
    chains: list[list[str]] = [tokens]
    if not tokens:
        return chains
    head = Path(tokens[0]).name.lower()
    if head in ("sudo", "env", "nohup", "time", "nice"):
        idx = 1
        while idx < len(tokens) and (tokens[idx].startswith("-") or "=" in tokens[idx]):
            idx += 1
        if idx < len(tokens):
            chains.extend(_unwrap_tokens(tokens[idx:]))
    elif head in ("sh", "bash", "zsh", "dash"):
        for idx, tok in enumerate(tokens[:-1]):
            if tok in ("-c", "-lc"):
                try:
                    sub = shlex.split(tokens[idx + 1])
                except ValueError:
                    sub = tokens[idx + 1].split()
                chains.extend(_unwrap_tokens(sub))
                break
    return chains


def _check_rm_destructive(tokens: list[str]) -> str | None:
    if not tokens or Path(tokens[0]).name.lower() != "rm":
        return None
    has_r = False
    has_f = False
    targets: list[str] = []
    for tok in tokens[1:]:
        if tok == "--":
            continue
        if tok.startswith("--"):
            if tok == "--recursive":
                has_r = True
            elif tok == "--force":
                has_f = True
        elif tok.startswith("-") and len(tok) > 1:
            flags = tok[1:].lower()
            if "r" in flags:
                has_r = True
            if "f" in flags:
                has_f = True
        else:
            targets.append(tok)
    if not (has_r and has_f):
        return None
    dangerous_roots = {"/", "/*", "~", "~/", "/etc", "/usr", "/var", "/boot", "/dev", "/proc", "/bin", "/lib"}
    for t in targets:
        norm = posixpath.normpath(t)
        if t in dangerous_roots or norm in dangerous_roots:
            return f"Destructive recursive deletion blocked on '{t}'"
    return None


def _check_git_add_sdp(tokens: list[str]) -> str | None:
    if len(tokens) < 3 or Path(tokens[0]).name.lower() != "git" or tokens[1] != "add":
        return None
    sdp_markers = [
        m
        for m in (
            os.environ.get("QNX_HOST"),
            os.environ.get("QNX_TARGET"),
            "$QNX_HOST",
            "${QNX_HOST}",
            "$QNX_TARGET",
            "${QNX_TARGET}",
            "$QNX_ROOT",
            "${QNX_ROOT}",
            "qnx800",
            "qnxsdp",
        )
        if m
    ]
    for tok in tokens[2:]:
        if tok.startswith("-"):
            continue
        for marker in sdp_markers:
            if marker in tok:
                return f"Staging QNX SDP path '{tok}' in git is blocked."
    return None


def _is_scp_read_only(tokens: list[str]) -> bool:
    """True if `scp` copies FROM remote TO local (no remote destination)."""
    args = [t for t in tokens[1:] if not t.startswith("-")]
    if len(args) < 2:
        return False
    dest = args[-1]
    return ":" not in dest


def _check_ssh_write(tokens: list[str], cmd_str: str) -> bool:
    if not tokens:
        return False
    head = Path(tokens[0]).name.lower()
    if head == "scp":
        return not _is_scp_read_only(tokens)
    if head in ("ssh", "rsync"):
        if head == "rsync":
            args = [t for t in tokens[1:] if not t.startswith("-")]
            return bool(args and ":" in args[-1])
        # For ssh, check if a remote command contains write/destructive tokens or redirection
        if ">" in cmd_str:
            return True
        lower_tokens = [t.lower() for t in tokens[1:]]
        return any(wt in " ".join(lower_tokens) for wt in _REMOTE_WRITE_TOKENS)
    return False


def evaluate(payload: dict[str, Any]) -> dict[str, Any]:
    payload = normalize_payload(payload)
    cmd = str(payload.get("command") or payload.get("cmd") or payload.get("raw") or "").strip()
    if not cmd:
        return {"hook": "H3_pre_shell", "decision": "allow", "reason": "Empty command."}

    if re.search(r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:", cmd):
        return {"hook": "H3_pre_shell", "decision": "block", "reason": "Fork bomb pattern blocked", "command": cmd}
    if re.search(r"\bmkfs(?:\.[a-z0-9]+)?\b", cmd):
        return {"hook": "H3_pre_shell", "decision": "block", "reason": "Filesystem formatting command (mkfs) blocked", "command": cmd}
    if re.search(r"\bdd\b.*\bof=/dev/", cmd):
        return {"hook": "H3_pre_shell", "decision": "block", "reason": "Raw block device write (dd of=/dev/...) blocked", "command": cmd}

    try:
        top_tokens = shlex.split(cmd)
    except ValueError:
        top_tokens = cmd.split()

    ssh_approved = bool(payload.get("ssh_approved")) or os.environ.get("QAK_SSH_APPROVED") == "1"

    # Split simple compound commands on ;, &&, ||, |
    segments: list[list[str]] = []
    cur: list[str] = []
    for tok in top_tokens:
        if tok in (";", "&&", "||", "|"):
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)

    for seg in segments:
        for tokens in _unwrap_tokens(seg):
            if not tokens:
                continue
            rm_err = _check_rm_destructive(tokens)
            if rm_err:
                return {"hook": "H3_pre_shell", "decision": "block", "reason": rm_err, "command": cmd}
            git_err = _check_git_add_sdp(tokens)
            if git_err:
                return {"hook": "H3_pre_shell", "decision": "block", "reason": git_err, "command": cmd}
            if Path(tokens[0]).name.lower() == "mkqnximage" and not ssh_approved:
                return {
                    "hook": "H3_pre_shell",
                    "decision": "block",
                    "reason": "Direct mkqnximage outside managed target driver blocked (set QAK_SSH_APPROVED=1 or use qnx_target_up).",
                    "command": cmd,
                }
            if _check_ssh_write(tokens, cmd) and not ssh_approved:
                return {
                    "hook": "H3_pre_shell",
                    "decision": "block",
                    "reason": "Unapproved SSH/SCP target write blocked. Set ssh_approved or issue an L3 approval token.",
                    "command": cmd,
                }

    return {
        "hook": "H3_pre_shell",
        "decision": "allow",
        "reason": "Command passed H3 shell safety checks.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="H3 Pre-Shell Safety Hook")
    parser.add_argument("--hook", default="H3_pre_shell", help="Logical hook ID")
    parser.parse_args(argv)
    payload = read_stdin_json()
    res = evaluate(payload)
    return emit_hook_result(payload, res)


if __name__ == "__main__":
    raise SystemExit(main())
