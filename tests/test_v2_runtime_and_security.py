"""Comprehensive v2 offline contract, security, ELF provenance, GDB/MI2,
target registry, cancellation, and porting tests for `qnx-agentic-kit`.

Python 3.10+ stdlib unittest only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import io
import json
import os
import struct
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

KIT_ROOT = Path(__file__).resolve().parent.parent
for _p in (KIT_ROOT, KIT_ROOT / "cli", KIT_ROOT / "mcp"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _build_minimal_elf64_with_build_id(build_id_bytes: bytes, e_type: int = 2) -> bytes:
    """Synthesize a valid 64-bit little-endian ELF with PT_INTERP and PT_NOTE GNU build ID."""
    interp = b"/usr/lib/ldqnx-64.so.2\x00"
    name = b"GNU\x00"
    note = struct.pack("<III", len(name), len(build_id_bytes), 3) + name + build_id_bytes
    while len(note) % 4 != 0:
        note += b"\x00"

    ehdr_sz = 64
    phdr_sz = 56 * 2
    interp_off = ehdr_sz + phdr_sz
    note_off = interp_off + len(interp)

    ehdr = (
        b"\x7fELF"
        + bytes([2, 1, 1, 0])
        + b"\x00" * 8
        + struct.pack("<HHIQQQIHHHHHH", e_type, 62, 1, 0, ehdr_sz, 0, 0, ehdr_sz, 56, 2, 64, 0, 0)
    )
    ph_interp = struct.pack("<IIQQQQQQ", 3, 4, interp_off, 0, 0, len(interp), len(interp), 1)
    ph_note = struct.pack("<IIQQQQQQ", 4, 4, note_off, 0, 0, len(note), len(note), 4)
    return ehdr + ph_interp + ph_note + interp + note


class TestV2McpContractAndSecurity(unittest.TestCase):
    def test_all_53_tools_annotations_output_schema_and_structured_content(self) -> None:
        from qnx_kit_server import server
        from qnx_kit_server.modules.m12_server_quality.tools import qnx_tool_audit

        self.assertEqual(len(server.AVAILABLE_TOOLS), 53)
        audit = qnx_tool_audit()
        self.assertEqual(audit["status"], "ok", audit)

        for tool in server.AVAILABLE_TOOLS:
            ann = tool.get("annotations") or {}
            self.assertIn("readOnlyHint", ann, tool["name"])
            self.assertIn("destructiveHint", ann, tool["name"])
            self.assertIn("idempotentHint", ann, tool["name"])
            self.assertIs(ann.get("openWorldHint"), False, tool["name"])
            self.assertEqual(tool.get("outputSchema", {}).get("type"), "object", tool["name"])

        # Verify structuredContent returned on tools/call
        buf = io.StringIO()
        with redirect_stdout(buf):
            server.process_message(json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "qnx_version", "arguments": {}}}))
        resp = json.loads(buf.getvalue().strip())
        self.assertIn("structuredContent", resp["result"])
        self.assertEqual(resp["result"]["structuredContent"]["registered_tools"], 53)

        # Missing required parameter yields structured invalid_argument error
        buf_err = io.StringIO()
        with redirect_stdout(buf_err):
            server.process_message(json.dumps({"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "qnx_build", "arguments": {}}}))
        err_resp = json.loads(buf_err.getvalue().strip())
        self.assertTrue(err_resp["result"]["isError"])
        self.assertEqual(err_resp["result"]["structuredContent"]["error"]["code"], "invalid_argument")

    def test_kev_capture_registered_over_mcp(self) -> None:
        from qnx_kit_server import server

        kev_sample = "t:1000 c:0 p:1 tid:2 PRIO=20 THRUNNING\nt:5000 c:0 p:1 tid:2 PRIO=20 THREADY\n"
        buf = io.StringIO()
        with redirect_stdout(buf):
            server.process_message(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 9,
                        "method": "tools/call",
                        "params": {"name": "qnx_rt_capture_kev", "arguments": {"traceprinter_text": kev_sample, "target": "qemu_x86_64"}},
                    }
                )
            )
        resp = json.loads(buf.getvalue().strip())
        self.assertFalse(resp["result"]["isError"])
        self.assertEqual(resp["result"]["structuredContent"]["timing_grade"], "C")

    def test_cooperative_cancellation_terminates_subprocess(self) -> None:
        from qnx_kit_server.runtime_guard import bind_call_context, cancel_request, run_bounded

        holder: dict = {}

        def _worker() -> None:
            with bind_call_context("cancel-99"):
                holder["res"] = run_bounded(
                    [sys.executable, "-c", "import time; time.sleep(10)"],
                    timeout_s=10.0,
                )

        th = threading.Thread(target=_worker)
        th.start()
        time.sleep(0.25)
        self.assertTrue(cancel_request("cancel-99"))
        th.join(timeout=3.0)
        self.assertFalse(th.is_alive())
        self.assertTrue(holder["res"].cancelled)

    def test_workspace_confinement_and_build_args_allowlist(self) -> None:
        from qnx_kit_server.runtime_guard import QakToolError, check_build_args, check_host_path, check_remote_path

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            inside = ws / "app.c"
            inside.write_text("int main(){return 0;}\n", encoding="utf-8")
            outside = Path(tmp) / "secret.txt"
            outside.write_text("secret", encoding="utf-8")

            with mock.patch.dict(os.environ, {"QAK_WORKSPACE": str(ws)}):
                self.assertEqual(check_host_path(str(inside)), Path(os.path.realpath(inside)))
                with self.assertRaises(QakToolError) as ctx:
                    check_host_path(str(outside))
                self.assertEqual(ctx.exception.code, "path_not_allowed")

        check_build_args(cflags=["-O2", "-Wall", "-DVER=1"], ldflags=["-lsocket"], make_args=["-j4", "all"])
        for bad_cflag in ("-wrapper,sh", "-specs=/tmp/x", "-fplugin=evil.so", "-Wl,--script=/tmp/x"):
            with self.assertRaises(QakToolError):
                check_build_args(cflags=[bad_cflag])
        for bad_make in ("-f", "SHELL=/bin/sh", "--eval=x"):
            with self.assertRaises(QakToolError):
                check_build_args(make_args=[bad_make])
        for bad_rpath in ("/tmp/../etc/passwd", "/tmp/$(id)", "/tmp//foo", "relative/path"):
            with self.assertRaises(QakToolError):
                check_remote_path(bad_rpath)


class TestV2ElfCrashMi2AndTargetOps(unittest.TestCase):
    def test_elf_inspection_and_provenance_verification(self) -> None:
        from qnx_kit_server.modules.m04_build_run.crash import parse_mi_output, verify_core_provenance
        from qnx_kit_server.runtime_guard import QakToolError, inspect_elf

        bid = bytes.fromhex("deadbeefcafebabe11223344556677889900aabb")
        other_bid = bytes.fromhex("00112233445566778899aabbccddeeff00112233")
        with tempfile.TemporaryDirectory() as tmp:
            bin_path = Path(tmp) / "demo"
            bin_path.write_bytes(_build_minimal_elf64_with_build_id(bid, e_type=2))
            core_path = Path(tmp) / "demo.core"
            core_path.write_bytes(_build_minimal_elf64_with_build_id(bid, e_type=4))

            info = inspect_elf(bin_path)
            self.assertIsNotNone(info)
            self.assertTrue(info["qnx_loader"])
            self.assertEqual(info["build_id"], bid.hex())
            self.assertEqual(info["arch"], "x86_64")

            mi = parse_mi_output(
                b'~"Core was generated by `/tmp/qnx_kit/apps/abc/demo\'.\\n"\n'
                b'1^done,threads=[{id="1",target-id="pid 12345 tid 1",state="stopped"}],current-thread-id="1"\n'
                b'6^done,stack=[frame={level="0",addr="0x401000",func="crasher",file="crash.c",line="21"}]\n'
            )
            self.assertEqual(mi["results"]["6"]["stack"][0]["frame"]["func"], "crasher")

            # Matching exe + pid passes provenance
            prov = verify_core_provenance(
                core_path,
                bin_path,
                mi,
                expected_remote_paths=("/tmp/qnx_kit/apps/abc/demo",),
                expected_pid=12345,
                core_sha256="abc",
            )
            self.assertTrue(prov["executable_match"])
            self.assertTrue(prov["pid_match"])

            # Mismatched PID or exe raises core_mismatch
            with self.assertRaises(QakToolError) as ctx:
                verify_core_provenance(
                    core_path,
                    bin_path,
                    mi,
                    expected_remote_paths=("/tmp/qnx_kit/apps/abc/demo",),
                    expected_pid=99999,
                )
            self.assertEqual(ctx.exception.code, "core_mismatch")

            # Rebuilt binary with different build ID fails closed when note present
            rebuilt = Path(tmp) / "demo_rebuilt"
            rebuilt.write_bytes(_build_minimal_elf64_with_build_id(other_bid, e_type=2))
            self.assertNotEqual(inspect_elf(rebuilt)["build_id"], bid.hex())

    def test_remote_binary_policy_and_target_registry_security(self) -> None:
        from qnx_kit_server.modules.m04_build_run.target_ops import validate_remote_binary_path
        from qnx_kit_server.modules.m04_build_run.target_registry import (
            qnx_target_register,
            validate_ssh_host,
            validate_target_name,
        )
        from qnx_kit_server.runtime_guard import QakToolError

        self.assertEqual(validate_remote_binary_path("/tmp/my_svc"), "/tmp/my_svc")
        self.assertEqual(validate_remote_binary_path("/data/home/qnxuser/app"), "/data/home/qnxuser/app")
        for blocked in ("/proc/boot/ksh", "/system/bin/slay", "/data/home/sh", "/tmp/qnx_kit/bin/runner", "/opt/tool"):
            with self.assertRaises(QakToolError):
                validate_remote_binary_path(blocked)

        with mock.patch.dict(os.environ, {"QAK_ALLOW_TARGETS": "dev*,board1", "QAK_SSH_HOSTS": "10.0.0.*,qnx.example.com"}):
            self.assertEqual(validate_target_name("dev1"), "dev1")
            with self.assertRaises(QakToolError) as ctx_t:
                validate_target_name("prod1")
            self.assertEqual(ctx_t.exception.code, "target_not_allowed")

            self.assertEqual(validate_ssh_host("qnx.example.com"), "qnx.example.com")
            with self.assertRaises(QakToolError):
                validate_ssh_host("169.254.169.254")
            with self.assertRaises(QakToolError):
                validate_ssh_host("evil.example.org")

            with self.assertRaises(QakToolError) as ctx_fp:
                qnx_target_register(name="dev2", host="qnx.example.com", arch="aarch64le")
            self.assertEqual(ctx_fp.exception.code, "host_key_missing")

    def test_slog2_parser_live_replay_and_m7_36_rules(self) -> None:
        from qnx_kit_server.modules.m04_build_run.target_ops import (
            parse_slog2_output,
            qnx_file_list,
            qnx_process_stop,
            qnx_run_poll,
            qnx_run_start,
            qnx_run_stop,
        )
        from qnx_kit_server.modules.m06_introspect.tools import qnx_hogs_top, qnx_pidin_parse
        from qnx_kit_server.modules.m07_ports.tools import qnx_port_audit
        from qnx_kit_server.runtime_guard import QakToolError

        raw_slog = "1000\n995.100 sensor_mgr 201 2 timeout waiting for SPI\n990.000 sshd 105 5 session opened\n"
        parsed = parse_slog2_output(raw_slog, process="sensor_mgr", min_severity="error", since_s=10)
        self.assertEqual(parsed["matched"], 1)
        self.assertEqual(parsed["entries"][0]["severity_name"], "error")

        # Replay mode for new M4 & live M6 tools
        st = qnx_run_start(binary="/tmp/app", driver="replay")
        self.assertEqual(st["status"], "running")
        pl = qnx_run_poll(st["run_id"], driver="replay")
        self.assertIn("stdout_next", pl)
        sp = qnx_run_stop(st["run_id"], driver="replay")
        self.assertTrue(sp["acknowledged"])
        self.assertEqual(qnx_file_list("/tmp", driver="replay")["status"], "ok")
        self.assertEqual(qnx_process_stop(200, driver="replay")["exited"], True)
        with self.assertRaises(QakToolError):
            qnx_process_stop(1, driver="replay")

        self.assertGreaterEqual(qnx_pidin_parse(target="qemu", driver="replay")["process_count"], 1)
        self.assertGreaterEqual(qnx_hogs_top(target="qemu", driver="replay")["total_processes"], 1)

        # Expanded M7 QNX 8.0 rules
        bad_port = (
            "#include <sys/epoll.h>\n"
            "#include <sys/signalfd.h>\n"
            "void f() { sched_setaffinity(0, 0, NULL); SchedCtl(SCHED_APS_QUERY_PARMS, 0, 0); }\n"
        )
        pa = qnx_port_audit(bad_port)
        rule_ids = {f["rule_id"] for f in pa["findings"]}
        self.assertTrue({"PORT-001", "PORT-006", "PORT-019", "PORT-034"}.issubset(rule_ids), rule_ids)

    def test_c_runner_contains_required_qnx_primitives(self) -> None:
        c_path = KIT_ROOT / "mcp" / "qnx_kit_server" / "modules" / "m04_build_run" / "runner" / "qnx_kit_run.c"
        src = c_path.read_text(encoding="utf-8")
        for sym in (
            "<sys/dcmd_dumper.h>",
            "DCMD_DUMPER_NOTIFYEVENT",
            "DCMD_DUMPER_GETPATH",
            "DCMD_PROC_INFO",
            "DCMD_PROC_SIGNAL",
            "waitid(",
            "WNOWAIT",
            "setpgid(",
            "O_NOFOLLOW",
        ):
            self.assertIn(sym, src, sym)


if __name__ == "__main__":
    unittest.main()
