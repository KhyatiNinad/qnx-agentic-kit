"""L3 target-actuate approval token issuer and verifier (`qak approve`).

Tokens are HMAC-SHA256 signed payloads bound to an action, target, nonce, and TTL.
Single-use nonces are tracked in ``~/.qnx_kit/used_nonces.jsonl`` (overridable via
``QNX_KIT_USED_NONCES_PATH``).

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

TOKEN_PREFIX = "qak-l3-"


@contextlib.contextmanager
def _file_lock(lock_path: Path) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as fh:
        if os.name == "nt":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _key_path() -> Path:
    override = os.environ.get("QNX_KIT_APPROVAL_KEY_PATH")
    if override:
        return Path(override)
    return Path.home() / ".qnx_kit" / "approval_key"


def _used_nonces_path() -> Path:
    override = os.environ.get("QNX_KIT_USED_NONCES_PATH")
    if override:
        return Path(override)
    return Path.home() / ".qnx_kit" / "used_nonces.jsonl"


def _get_signing_key(create: bool = False) -> Optional[bytes]:
    env_key = os.environ.get("QNX_KIT_APPROVAL_KEY")
    if env_key:
        stripped = env_key.strip().encode("utf-8")
        return stripped if stripped else None
    path = _key_path()
    if path.is_file():
        key = path.read_bytes().strip()
        if not key:
            return None
        return key
    if not create:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(32).encode("utf-8")
    path.write_bytes(key)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key


def _sign(payload_b64: str, key: bytes) -> str:
    return hmac.new(key, payload_b64.encode("ascii"), hashlib.sha256).hexdigest()


def _is_and_mark_nonce_used(nonce: str, expires_at: int, consume: bool) -> bool:
    """Return True if nonce already consumed; if consume=True and unused, record it."""
    if not nonce:
        return True
    path = _used_nonces_path()
    lock_file = path.with_suffix(".lock")
    with _file_lock(lock_file):
        now = int(time.time())
        kept: List[dict[str, Any]] = []
        if path.is_file():
            for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    rec = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if rec.get("nonce") == nonce:
                    return True
                if int(rec.get("expires_at", 0)) >= now:
                    kept.append(rec)
        if consume:
            kept.append({"nonce": nonce, "expires_at": expires_at, "consumed_at": now})
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "".join(json.dumps(r, sort_keys=True) + "\n" for r in kept),
                encoding="utf-8",
            )
    return False


def issue_token(
    action: str,
    target: str = "*",
    ttl_seconds: int = 3600,
    issuer: str = "qak-cli",
) -> Dict[str, Any]:
    """Issue a signed single-use L3 target-actuate approval token."""
    if not action or not action.strip():
        raise ValueError("action must be non-empty")
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be positive")
    now = int(time.time())
    payload = {
        "level": "L3",
        "action": action,
        "target": target,
        "issuer": issuer,
        "issued_at": now,
        "expires_at": now + ttl_seconds,
        "nonce": secrets.token_hex(12),
    }
    raw_json = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw_json).decode("ascii").rstrip("=")
    key = _get_signing_key(create=True)
    if key is None:
        raise ValueError("Approval signing key is empty or unavailable")
    sig = _sign(payload_b64, key)
    token = f"{TOKEN_PREFIX}{payload_b64}.{sig}"
    return {
        "status": "ok",
        "token": token,
        "payload": payload,
    }


def verify_token(
    token: str,
    action: Optional[str] = None,
    target: Optional[str] = None,
    consume: bool = False,
) -> Dict[str, Any]:
    """Verify an L3 approval token's signature, timestamps, scope, and single-use nonce."""
    if not token or not token.startswith(TOKEN_PREFIX) or "." not in token:
        return {"status": "error", "valid": False, "reason": "Malformed token format"}

    body = token[len(TOKEN_PREFIX) :]
    payload_b64, sig = body.rsplit(".", 1)
    key = _get_signing_key(create=False)
    if key is None:
        return {"status": "error", "valid": False, "reason": "Approval signing key not found or empty"}

    expected_sig = _sign(payload_b64, key)
    if not hmac.compare_digest(sig, expected_sig):
        return {"status": "error", "valid": False, "reason": "Invalid signature"}

    padded = payload_b64 + "=" * (-len(payload_b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "valid": False, "reason": f"Corrupt payload: {exc}"}

    if not isinstance(payload, dict):
        return {"status": "error", "valid": False, "reason": "Invalid payload object"}

    now = int(time.time())
    issued_at = int(payload.get("issued_at", 0))
    expires_at = int(payload.get("expires_at", 0))
    if issued_at > now + 60:
        return {"status": "error", "valid": False, "reason": "Token issued_at in the future", "payload": payload}
    if now > expires_at:
        return {"status": "error", "valid": False, "reason": "Token expired", "payload": payload}

    if action and payload.get("action") not in (action, "*"):
        return {
            "status": "error",
            "valid": False,
            "reason": f"Action mismatch (token='{payload.get('action')}', required='{action}')",
            "payload": payload,
        }

    if target and payload.get("target") not in (target, "*"):
        return {
            "status": "error",
            "valid": False,
            "reason": f"Target mismatch (token='{payload.get('target')}', required='{target}')",
            "payload": payload,
        }

    nonce = str(payload.get("nonce") or "")
    if _is_and_mark_nonce_used(nonce, expires_at, consume=consume):
        return {"status": "error", "valid": False, "reason": "Token nonce already consumed (replay blocked)", "payload": payload}

    return {"status": "ok", "valid": True, "payload": payload}


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point for `qak approve`."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    # Support shorthand `qak approve <action> [--target ...]` per plan §4.11
    if raw_argv and raw_argv[0] not in ("issue", "verify", "-h", "--help"):
        if not raw_argv[0].startswith("-"):
            raw_argv = ["issue", "--action", raw_argv[0], *raw_argv[1:]]

    parser = argparse.ArgumentParser(
        prog="qak approve",
        description="Issue or verify single-use L3 target-actuate approval tokens.",
    )
    sub = parser.add_subparsers(dest="subcommand", help="Approve actions")

    p_issue = sub.add_parser("issue", help="Issue a signed L3 approval token")
    p_issue.add_argument("--action", required=True, help="Permitted action (e.g. deploy, slay, reboot)")
    p_issue.add_argument("--target", default="*", help="Target identifier (default: *)")
    p_issue.add_argument("--ttl", type=int, default=3600, help="Token TTL in seconds (default: 3600)")
    p_issue.add_argument("--issuer", default="qak-cli", help="Issuer label")
    p_issue.add_argument("--json", action="store_true", help="Output JSON")

    p_verify = sub.add_parser("verify", help="Verify an L3 approval token")
    p_verify.add_argument("--token", required=True, help="Approval token string")
    p_verify.add_argument("--action", default=None, help="Required action")
    p_verify.add_argument("--target", default=None, help="Required target")
    p_verify.add_argument("--consume", action="store_true", help="Consume single-use nonce")
    p_verify.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args(raw_argv)
    if not args.subcommand:
        parser.print_help()
        return 0

    if args.subcommand == "issue":
        try:
            res = issue_token(
                action=args.action,
                target=args.target,
                ttl_seconds=args.ttl,
                issuer=args.issuer,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(res["token"])
        return 0

    if args.subcommand == "verify":
        res = verify_token(token=args.token, action=args.action, target=args.target, consume=args.consume)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            if res["valid"]:
                p = res["payload"]
                print(f"[qak approve] VALID | action={p.get('action')} | target={p.get('target')}")
            else:
                print(f"[qak approve] INVALID | {res.get('reason')}", file=sys.stderr)
        return 0 if res["valid"] else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
