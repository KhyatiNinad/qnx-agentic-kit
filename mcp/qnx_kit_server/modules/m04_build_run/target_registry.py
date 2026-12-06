"""
Multi-target registry, allowlist policy, SSH host-key fingerprint pinning,
and per-target locking for QNX 8.0 QEMU and SSH-only hardware/AMI targets.

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import contextlib
import fnmatch
import ipaddress
import json
import os
import re
import shlex
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from ...runtime_guard import QakToolError, run_bounded
from .sdk_env import normalize_arch, state_root, targets_root

_TARGET_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
_SSH_USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
_FINGERPRINT_RE = re.compile(r"^SHA256:[A-Za-z0-9+/]{43}=?$")
_HOST_TOKEN_RE = re.compile(r"^[A-Za-z0-9._:-]{1,253}$")


def allowlist_patterns() -> List[str]:
    raw = os.environ.get("QAK_ALLOW_TARGETS") or os.environ.get("QNX_MCP_ALLOW_TARGETS") or ""
    return [p.strip() for p in raw.split(",") if p.strip()]


def ssh_host_patterns() -> List[str]:
    raw = os.environ.get("QAK_SSH_HOSTS") or os.environ.get("QNX_MCP_SSH_HOSTS") or ""
    return [p.strip() for p in raw.split(",") if p.strip()]


def trust_first_use_enabled() -> bool:
    return (os.environ.get("QAK_TRUST_FIRST_USE") or os.environ.get("QNX_MCP_TRUST_FIRST_USE") or "") == "1"


def validate_target_name(name: str, *, enforce_allowlist: bool = True) -> str:
    if not isinstance(name, str) or not _TARGET_NAME_RE.fullmatch(name):
        raise QakToolError(
            "invalid_argument",
            f"Invalid target name {name!r}: must match [a-z][a-z0-9_-]{{0,31}}.",
        )
    if enforce_allowlist:
        pats = allowlist_patterns()
        if pats and not any(fnmatch.fnmatchcase(name, pat) for pat in pats):
            raise QakToolError(
                "target_not_allowed",
                f"Target {name!r} is outside QAK_ALLOW_TARGETS ({pats}).",
                hint="Choose an allowlisted target or ask the operator to update QAK_ALLOW_TARGETS.",
            )
    return name


def validate_ssh_host(host: str) -> str:
    """Validate remote SSH host against QAK_SSH_HOSTS and block metadata/link-local IPs."""
    if not isinstance(host, str) or not _HOST_TOKEN_RE.fullmatch(host):
        raise QakToolError("invalid_argument", f"Invalid SSH host {host!r}.")
    pats = ssh_host_patterns()
    if not pats or not any(fnmatch.fnmatchcase(host.lower(), pat.lower()) for pat in pats):
        raise QakToolError(
            "ssh_host_not_allowed",
            f"Host {host!r} is not allowed by QAK_SSH_HOSTS.",
            hint="Ask the operator to set QAK_SSH_HOSTS to include this machine.",
        )
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
        if ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
            raise QakToolError("ssh_host_not_allowed", f"Refused reserved/link-local IP address {host!r}.")
        if isinstance(ip, ipaddress.IPv6Address) and ip in ipaddress.ip_network("fc00::/7"):
            raise QakToolError("ssh_host_not_allowed", f"Refused IPv6 unique-local address {host!r}.")
    except ValueError:
        # Hostname rather than literal IP; reject integer-encoded IP forms (e.g. 2130706433)
        if host.isdigit():
            raise QakToolError("invalid_argument", f"Numeric-encoded host {host!r} is not permitted.")
    return host


def target_dir(name: str) -> Path:
    d = targets_root() / name
    if d.is_symlink():
        raise QakToolError("target_not_allowed", f"Target directory {d} must not be a symlink.")
    return d


def target_state_dir(name: str) -> Path:
    d = state_root() / "targets" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def known_hosts_path(name: str) -> Path:
    return target_state_dir(name) / "known_hosts"


@contextlib.contextmanager
def target_lock(name: str, *, exclusive: bool = False):
    """Cross-process lock on a target's state directory."""
    lock_file = target_state_dir(name) / "target.lock"
    fh = open(lock_file, "a+", encoding="utf-8")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield
    finally:
        with contextlib.suppress(OSError):
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


def _ssh_base_options(name: str, *, strict: bool = True, key: Optional[str] = None, port: int = 22) -> List[str]:
    kh = known_hosts_path(name)
    opts = [
        "-o", "BatchMode=yes",
        "-o", "IdentitiesOnly=yes",
        "-o", "PreferredAuthentications=publickey",
        "-o", "ForwardAgent=no",
        "-o", "ForwardX11=no",
        "-o", "ConnectTimeout=5",
        "-o", "ServerAliveInterval=10",
        "-o", "ServerAliveCountMax=3",
        "-o", "HashKnownHosts=no",
        "-o", "CheckHostIP=no",
        "-o", "UpdateHostKeys=no",
        "-o", f"HostKeyAlias=qak-{name}",
        "-o", f"UserKnownHostsFile={kh}",
        "-o", f"StrictHostKeyChecking={'yes' if strict else 'accept-new'}",
    ]
    if key:
        opts.extend(["-i", key])
    return opts


def _verify_fingerprint(kh_path: Path, expected_fp: str) -> bool:
    keygen = shutil.which("ssh-keygen")
    if not keygen or not kh_path.is_file():
        return False
    res = run_bounded([keygen, "-l", "-f", str(kh_path)], timeout_s=10.0)
    if res.returncode != 0:
        return False
    out = res.stdout.decode("utf-8", "replace")
    return any(expected_fp in line.split() for line in out.splitlines())


def qnx_target_register(
    name: str,
    host: str,
    arch: str = "aarch64le",
    user: str = "qnxuser",
    port: int = 22,
    key: Optional[str] = None,
    host_key_fingerprint: Optional[str] = None,
) -> Dict[str, Any]:
    """Register an existing QNX 8.0 target reachable over SSH (hardware board or QNX AMI)."""
    # Registration requires explicit QAK_ALLOW_TARGETS when set, or valid target name
    validate_target_name(name, enforce_allowlist=bool(allowlist_patterns()))
    norm_arch = normalize_arch(arch)
    validate_ssh_host(host)
    if not _SSH_USER_RE.fullmatch(user):
        raise QakToolError("invalid_argument", f"Invalid SSH user {user!r}.")
    if not (1 <= int(port) <= 65535):
        raise QakToolError("invalid_argument", f"Invalid port {port}.")
    if host_key_fingerprint:
        if not _FINGERPRINT_RE.fullmatch(host_key_fingerprint):
            raise QakToolError(
                "invalid_argument",
                "host_key_fingerprint must be SHA256:<43 base64 chars>.",
            )
    elif not trust_first_use_enabled():
        raise QakToolError(
            "host_key_missing",
            "host_key_fingerprint is required unless QAK_TRUST_FIRST_USE=1 is explicitly set.",
            hint="Provide the target's SSH host key SHA256 fingerprint.",
        )

    tdir = target_dir(name)
    if (tdir / "local" / "options").is_file() or (tdir / "ssh-target.json").is_file():
        raise QakToolError("target_exists", f"Target {name!r} already exists.")

    ssh_bin = shutil.which("ssh")
    if not ssh_bin:
        raise QakToolError("tool_missing", "OpenSSH client (`ssh`) not found in PATH.")

    tdir.mkdir(parents=True, exist_ok=True)
    kh = known_hosts_path(name)
    if kh.exists():
        kh.unlink()

    try:
        probe_cmd = [
            ssh_bin,
            "-p", str(int(port)),
            *_ssh_base_options(name, strict=False, key=key, port=int(port)),
            f"{user}@{host}",
            "uname -m",
        ]
        res = run_bounded(probe_cmd, timeout_s=15.0)
        if res.returncode != 0:
            raise QakToolError(
                "ssh_failed",
                f"Initial SSH connection to {user}@{host}:{port} failed.",
                details={"stderr": res.stderr.decode("utf-8", "replace")[-400:]},
            )
        if host_key_fingerprint and not _verify_fingerprint(kh, host_key_fingerprint):
            raise QakToolError(
                "host_key_mismatch",
                f"Host key presented by {host} did not match fingerprint {host_key_fingerprint}.",
            )
        machine = res.stdout.decode("utf-8", "replace").strip()
        cfg_file = tdir / "ssh-target.json"
        payload = {
            "name": name,
            "kind": "ssh",
            "host": host,
            "port": int(port),
            "user": user,
            "arch": norm_arch,
            "key": key,
            "host_key_policy": "fingerprint" if host_key_fingerprint else "first_use",
            "host_key_fingerprint": host_key_fingerprint,
            "machine": machine,
            "registered_at": int(time.time()),
        }
        cfg_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        with contextlib.suppress(OSError):
            os.chmod(cfg_file, 0o600)
        return {"ok": True, "status": "ok", "registered": True, **payload}
    except Exception:
        shutil.rmtree(tdir, ignore_errors=True)
        if kh.exists():
            with contextlib.suppress(OSError):
                kh.unlink()
        raise


def qnx_target_unregister(name: str, confirm: str) -> Dict[str, Any]:
    """Remove an SSH-only target registration and local pin without touching the remote machine."""
    validate_target_name(name, enforce_allowlist=bool(allowlist_patterns()))
    if confirm != name:
        raise QakToolError("invalid_argument", "confirm must exactly match the target name.")
    tdir = target_dir(name)
    cfg = tdir / "ssh-target.json"
    if not cfg.is_file():
        raise QakToolError("target_not_found", f"SSH target {name!r} is not registered.")
    with target_lock(name, exclusive=True):
        shutil.rmtree(tdir, ignore_errors=True)
        shutil.rmtree(target_state_dir(name), ignore_errors=True)
    return {"ok": True, "status": "ok", "name": name, "unregistered": True}


def load_registered_target(name: str) -> Optional[Dict[str, Any]]:
    validate_target_name(name, enforce_allowlist=bool(allowlist_patterns()))
    tdir = target_dir(name)
    cfg = tdir / "ssh-target.json"
    if not cfg.is_file() or cfg.is_symlink():
        return None
    data = json.loads(cfg.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("kind") != "ssh":
        raise QakToolError("config_error", f"Corrupt ssh-target.json for {name!r}.")
    return data


def list_registered_targets() -> List[Dict[str, Any]]:
    pats = allowlist_patterns()
    out: List[Dict[str, Any]] = []
    root = targets_root()
    if not root.is_dir():
        return out
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or entry.is_symlink():
            continue
        name = entry.name
        if not _TARGET_NAME_RE.fullmatch(name):
            continue
        if pats and not any(fnmatch.fnmatchcase(name, p) for p in pats):
            continue
        cfg = entry / "ssh-target.json"
        if cfg.is_file():
            with contextlib.suppress(OSError, json.JSONDecodeError):
                d = json.loads(cfg.read_text(encoding="utf-8"))
                out.append(
                    {
                        "name": name,
                        "kind": "ssh",
                        "state": "registered",
                        "arch": d.get("arch", "aarch64le"),
                        "host": d.get("host"),
                        "port": d.get("port", 22),
                        "user": d.get("user", "qnxuser"),
                        "host_key_policy": d.get("host_key_policy", "fingerprint"),
                    }
                )
        elif (entry / "local" / "options").is_file():
            out.append({"name": name, "kind": "qemu", "state": "stopped", "directory": str(entry)})
    return out


def quote_argv(argv: List[str]) -> str:
    return " ".join(shlex.quote(a) for a in argv)
