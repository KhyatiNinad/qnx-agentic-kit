"""
Persistent background job manager for qnx-agentic-kit.

Stores job metadata in ~/.qnx_kit/jobs.json and captures stdout/stderr
to per-job log files in ~/.qnx_kit/job_logs/.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

_LOCK = threading.RLock()
_ACTIVE_PROCS: Dict[str, subprocess.Popen[bytes]] = {}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _jobs_file() -> Path:
    override = os.environ.get("QNX_KIT_JOBS_PATH")
    if override:
        return Path(override)
    return Path.home() / ".qnx_kit" / "jobs.json"


def _logs_dir() -> Path:
    return _jobs_file().parent / "job_logs"


def _load_jobs() -> Dict[str, Dict[str, Any]]:
    path = _jobs_file()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _file_lock_acquire(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+")
    if os.name == "nt":
        import msvcrt
        msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
    else:
        import fcntl
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
    return fh


def _file_lock_release(fh) -> None:
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    finally:
        fh.close()


def _save_jobs(jobs: Dict[str, Dict[str, Any]]) -> None:
    path = _jobs_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_fh = _file_lock_acquire(path.with_suffix(".lock"))
    try:
        tmp_path = path.with_name(f".{path.stem}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
        tmp_path.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
        os.replace(tmp_path, path)
    finally:
        _file_lock_release(lock_fh)


def _is_pid_alive(pid: Optional[int]) -> bool:
    if pid is None or pid <= 0:
        return False
    if os.name == "nt":
        import csv
        import io
        try:
            res = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            for row in csv.reader(io.StringIO(res.stdout)):
                if len(row) >= 2 and row[1].strip() == str(pid):
                    return True
            return False
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_log_tail(path_str: Optional[str], max_bytes: int = 32768) -> str:
    if not path_str:
        return ""
    path = Path(path_str)
    if not path.exists():
        return ""
    try:
        data = path.read_bytes()
        if len(data) > max_bytes:
            data = data[-max_bytes:]
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


def _terminate_pid(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            timeout=5,
            check=False,
        )
        return
    try:
        os.killpg(pid, signal.SIGTERM)
    except OSError:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            return
    import time
    time.sleep(0.2)
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass


def _watch_process(
    job_id: str,
    proc: subprocess.Popen[bytes],
    timeout_s: Optional[float],
) -> None:
    timed_out = False
    try:
        proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.SubprocessError:
            pass

    with _LOCK:
        _ACTIVE_PROCS.pop(job_id, None)
        jobs = _load_jobs()
        entry = jobs.get(job_id)
        if entry is not None:
            if entry.get("status") != "cancelled":
                if timed_out:
                    entry["status"] = "timed_out"
                elif proc.returncode == 0:
                    entry["status"] = "completed"
                else:
                    entry["status"] = "failed"
            entry["exit_code"] = proc.returncode
            entry["finished_at"] = _utc_now()
            _save_jobs(jobs)


def _refresh_entry(job_id: str, entry: Dict[str, Any]) -> bool:
    """Refresh status of a persisted job entry. Returns True if modified."""
    if entry.get("status") != "running":
        return False

    proc = _ACTIVE_PROCS.get(job_id)
    if proc is not None:
        rc = proc.poll()
        if rc is None:
            return False
        try:
            proc.wait(timeout=1)
        except subprocess.SubprocessError:
            pass
        entry["exit_code"] = rc
        entry["status"] = "completed" if rc == 0 else "failed"
        entry["finished_at"] = _utc_now()
        return True

    if not _is_pid_alive(entry.get("pid")):
        entry["status"] = "exited"
        entry["finished_at"] = entry.get("finished_at") or _utc_now()
        return True

    return False


def job_start(
    cmd: Union[str, Sequence[str]],
    cwd: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    timeout_s: Optional[float] = None,
) -> str:
    """
    Start a background job and persist its metadata to ~/.qnx_kit/jobs.json.

    Returns the generated job_id string.
    """
    job_id = uuid.uuid4().hex[:12]
    logs_dir = _logs_dir()
    logs_dir.mkdir(parents=True, exist_ok=True)
    stdout_path = logs_dir / f"{job_id}.stdout.log"
    stderr_path = logs_dir / f"{job_id}.stderr.log"

    merged_env = os.environ.copy()
    if env:
        merged_env.update({str(k): str(v) for k, v in env.items()})

    if timeout_s is not None and timeout_s <= 0:
        raise ValueError("timeout_s must be > 0")
    use_shell = isinstance(cmd, str)
    stdout_fh = open(stdout_path, "wb")
    stderr_fh = open(stderr_path, "wb")

    popen_kwargs: Dict[str, Any] = {
        "cwd": cwd or None,
        "env": merged_env,
        "shell": use_shell,
        "stdout": stdout_fh,
        "stderr": stderr_fh,
    }
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True

    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    finally:
        stdout_fh.close()
        stderr_fh.close()

    record: Dict[str, Any] = {
        "job_id": job_id,
        "pid": proc.pid,
        "cmd": cmd if isinstance(cmd, str) else list(cmd),
        "cwd": cwd or os.getcwd(),
        "status": "running",
        "started_at": _utc_now(),
        "finished_at": None,
        "timeout_s": timeout_s,
        "exit_code": None,
        "stdout_path": str(stdout_path),
        "stderr_path": str(stderr_path),
    }

    with _LOCK:
        _ACTIVE_PROCS[job_id] = proc
        jobs = _load_jobs()
        jobs[job_id] = record
        _save_jobs(jobs)

    watcher = threading.Thread(
        target=_watch_process,
        args=(job_id, proc, timeout_s),
        daemon=True,
    )
    watcher.start()

    return job_id


def job_status(job_id: str, tail_lines: Optional[int] = None) -> Dict[str, Any]:
    """Return status and captured output for the given job_id."""
    with _LOCK:
        jobs = _load_jobs()
        entry = jobs.get(job_id)
        if entry is None:
            return {"status": "not_found", "job_id": job_id}
        if _refresh_entry(job_id, entry):
            _save_jobs(jobs)
        result = dict(entry)

    stdout = _read_log_tail(result.get("stdout_path"))
    stderr = _read_log_tail(result.get("stderr_path"))
    if tail_lines is not None and tail_lines > 0:
        stdout = "\n".join(stdout.splitlines()[-tail_lines:])
        stderr = "\n".join(stderr.splitlines()[-tail_lines:])
    result["stdout"] = stdout
    result["stderr"] = stderr
    return result


def job_cancel(job_id: str) -> Dict[str, Any]:
    """Cancel a running background job and persist the updated state."""
    with _LOCK:
        jobs = _load_jobs()
        entry = jobs.get(job_id)
        if entry is None:
            return {"status": "not_found", "job_id": job_id}

        _refresh_entry(job_id, entry)
        if entry.get("status") != "running":
            _save_jobs(jobs)
            return {
                "status": entry.get("status"),
                "job_id": job_id,
                "message": "Job is not running.",
            }

        proc = _ACTIVE_PROCS.get(job_id)
        if proc is not None:
            try:
                proc.terminate()
            except OSError:
                pass
        elif entry.get("pid"):
            _terminate_pid(int(entry["pid"]))

        entry["status"] = "cancelled"
        entry["finished_at"] = _utc_now()
        _save_jobs(jobs)
        return dict(entry)


def job_list() -> List[Dict[str, Any]]:
    """Return a list of all persisted jobs with refreshed status."""
    with _LOCK:
        jobs = _load_jobs()
        dirty = False
        for job_id, entry in jobs.items():
            if _refresh_entry(job_id, entry):
                dirty = True
        if dirty:
            _save_jobs(jobs)
        return [dict(v) for v in jobs.values()]
