"""End-to-end verification tests for qnx-agentic-kit fixes and Wave 1-3 deliverables.

Python 3.10+ stdlib unittest only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

KIT_ROOT = Path(__file__).resolve().parent.parent
if str(KIT_ROOT) not in sys.path:
    sys.path.insert(0, str(KIT_ROOT))
if str(KIT_ROOT / "cli") not in sys.path:
    sys.path.insert(0, str(KIT_ROOT / "cli"))
if str(KIT_ROOT / "mcp") not in sys.path:
    sys.path.insert(0, str(KIT_ROOT / "mcp"))


class TestQakCliAndSecurity(unittest.TestCase):
    def test_approve_single_use_nonce_and_empty_key_reject(self) -> None:
        from qak import approve

        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            key_file = tpath / "hmac.key"
            nonce_file = tpath / "used_nonces.jsonl"
            key_file.write_bytes(b"")

            with mock.patch.object(approve, "_key_path", return_value=key_file), mock.patch.object(
                approve, "_used_nonces_path", return_value=nonce_file
            ):
                self.assertIsNone(approve._get_signing_key(create=False))

                key_file.write_bytes(b"0123456789abcdef0123456789abcdef")
                tok_res = approve.issue_token("qnx_deploy_run", ttl_seconds=60)
                tok = tok_res["token"] if isinstance(tok_res, dict) else tok_res
                ok1 = approve.verify_token(tok, action="qnx_deploy_run", consume=True)
                self.assertTrue(ok1["valid"], ok1)
                # Replay of same nonce must fail closed
                ok2 = approve.verify_token(tok, action="qnx_deploy_run", consume=True)
                self.assertFalse(ok2["valid"])

    def test_h8_rejects_unauthenticated_token_and_spoofed_autonomy(self) -> None:
        from hooks.policy import h8_autonomy_guard as h8

        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            pol = tpath / "qak-policy.yaml"
            pol.write_text("autonomy_level: L2\n", encoding="utf-8")

            res = h8.evaluate(
                {
                    "tool": "qnx_deploy_run",
                    "autonomy_level": "L3",
                    "project_dir": str(tpath),
                    "arguments": json.dumps({"target": "hw:board1", "approval_token": "not-a-valid-token"}),
                }
            )
            self.assertEqual(res["decision"], "block")

            pol.write_text("autonomy_level: L3\n", encoding="utf-8")
            res2 = h8.evaluate(
                {
                    "tool": "qnx_deploy_run",
                    "project_dir": str(tpath),
                    "arguments": json.dumps({"target": "hw:board1", "approval_token": "not-a-valid-token"}),
                }
            )
            self.assertEqual(res2["decision"], "block")

    def test_h4_accepts_local_path(self) -> None:
        from hooks.policy import h4_mcp_guard as h4

        res = h4.evaluate(
            {
                "tool": "qnx_deploy_run",
                "arguments": {"local_path": "/tmp/app", "remote_path": "/tmp/app"},
            }
        )
        self.assertNotIn("binary", res.get("reason", ""))

    def test_h3_shell_injection_and_scp_read_vs_write(self) -> None:
        from hooks.policy import h3_pre_shell as h3

        self.assertEqual(h3.evaluate({"command": "sudo rm -r -f /"})["decision"], "block")
        self.assertEqual(h3.evaluate({"command": "sh -c 'rm -rf /etc'"})["decision"], "block")
        self.assertEqual(h3.evaluate({"command": "git add $QNX_TARGET/usr/include"})["decision"], "block")
        res_read = h3.evaluate({"command": "scp qnxuser@127.0.0.1:/var/log/slog ."})
        self.assertEqual(res_read["decision"], "allow", res_read)

    def test_h7_nested_secret_block(self) -> None:
        from hooks.policy import h7_secret_guard as h7

        res = h7.evaluate(
            {"arguments": {"nested": {"cmd": "curl https://admin:s3cr3tPass@example.com"}}}
        )
        self.assertEqual(res["decision"], "block")

    def test_replay_zip_slip_blocked(self) -> None:
        from qak import replay

        with tempfile.TemporaryDirectory() as tmp:
            zpath = Path(tmp) / "evil.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("../../outside.txt", "pwned")
                zf.writestr("manifest.json", json.dumps({"files": [{"path": "../../outside.txt", "sha256": "0" * 64}]}))
            try:
                res = replay.replay_bundle(str(zpath), verify_only=True)
                self.assertNotEqual(res.get("status"), "ok")
            except ValueError as exc:
                self.assertIn("traversal", str(exc).lower())
            self.assertFalse((Path(tmp) / "outside.txt").exists())

    def test_attest_uses_status_key(self) -> None:
        from qak import attest

        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger.jsonl"
            with mock.patch("qak.attest.run_doctor", return_value={"status": "ok", "checks": {}}):
                att = attest.generate_attestation(project_dir=Path(tmp), ledger_path=ledger)
                self.assertEqual(att["environment"]["overall"], "ok")


class TestMcpServerAndModules(unittest.TestCase):
    def test_server_imports_and_tool_audit(self) -> None:
        from qnx_kit_server import server
        from qnx_kit_server.modules.m12_server_quality.tools import qnx_mcp_health, qnx_tool_audit

        health = qnx_mcp_health()
        self.assertEqual(health["status"], "ok", health)
        self.assertEqual(health["registered_tools"], 53)

        audit = qnx_tool_audit()
        self.assertEqual(audit["status"], "ok", audit)
        self.assertEqual(audit["missing_handlers"], [])
        self.assertEqual(audit["orphan_handlers"], [])
        self.assertEqual(audit["schema_issues"], [])

    def test_server_parse_error_and_null_params(self) -> None:
        from qnx_kit_server import server

        buf = io.StringIO()
        with redirect_stdout(buf):
            server.process_message("{bad json")
        err_obj = json.loads(buf.getvalue().strip())
        self.assertEqual(err_obj["error"]["code"], -32700)

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            server.process_message(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": None}))
        ok_obj = json.loads(buf2.getvalue().strip())
        self.assertIn("result", ok_obj)

    def test_m01_ssrf_and_errno(self) -> None:
        from qnx_kit_server.modules.m01_docs.tools import qnx_docs_fetch, qnx_explain_error

        self.assertEqual(qnx_docs_fetch("file:///etc/passwd?qnx.com")["status"], "error")
        self.assertEqual(qnx_docs_fetch("https://qnx.com.evil.com/doc")["status"], "error")
        with mock.patch("qnx_kit_server.modules.m01_docs.indexer.fetch_page", return_value={"status": "error"}):
            res = qnx_explain_error("research")
            self.assertEqual(res["status"], "not_found")

    def test_m02_scaffold_ort_worker_and_budget_key(self) -> None:
        from qnx_kit_server.modules.m02_scaffold.tools import qnx_scaffold_project

        res = qnx_scaffold_project("my_worker", template="ort_worker", dry_run=True)
        self.assertEqual(res["status"], "ok")
        self.assertIn("src/ort_c_worker.c", res["files"])
        self.assertIn("max_p99_us:", res["files"]["qak-budgets.yaml"])

    def test_m03_lint_strings_and_single_line_loop(self) -> None:
        from qnx_kit_server.modules.m03_lint.tools import qnx_rt_lint

        clean_str = 'const char *msg = "_NTO_CHF_FIXED_PRIORITY PTHREAD_PRIO_NONE";\n'
        self.assertTrue(qnx_rt_lint(source_code=clean_str)["clean"])

        single_loop = "void f() { while (1) { malloc(64); } }\n"
        r3 = qnx_rt_lint(source_code=single_loop)
        self.assertFalse(r3["clean"])
        self.assertEqual(r3["findings"][0]["rule_id"], "R03")

    def test_m05_thready_and_timing_grade_and_comm_reply(self) -> None:
        from qnx_kit_server.modules.m05_evidence.rtl_core.ingest import build_task_profiles, parse_trace
        from qnx_kit_server.modules.m05_evidence.rtl_core.analyses import analyze_ipc_blocking, analyze_priority_inversions
        from qnx_kit_server.modules.m05_evidence.timing_grade import classify_timing_grade

        self.assertEqual(classify_timing_grade(target="qemu_aarch64_virt")["grade"], "C")
        self.assertEqual(classify_timing_grade(target="qnx_board_sim")["grade"], "C")

        events = parse_trace([
            {"timestamp_ns": 1000, "cpu": 0, "pid": "0x1a", "tid": 2, "priority": 20, "event_type": "THRUNNING", "name": "worker"},
            {"timestamp_ns": 6000, "cpu": 0, "pid": "0x1a", "tid": 2, "priority": 20, "event_type": "THREADY", "name": "worker"},
        ])
        profiles = build_task_profiles(events)
        self.assertAlmostEqual(profiles[0].wcet_us, 5.0, places=3)

        ipc_events = parse_trace([
            {"timestamp_ns": 1000, "tid": 5, "event_class": "COMM", "event_type": "SND_PULSE"},
            {"timestamp_ns": 4000, "tid": 5, "event_class": "COMM", "event_type": "COMM_REPLY"},
        ])
        ipc = analyze_ipc_blocking(ipc_events)
        self.assertEqual(ipc["count"], 1)
        self.assertAlmostEqual(ipc["max_us"], 3.0, places=3)

        inv_events = parse_trace([
            {"timestamp_ns": 1000, "cpu": 0, "tid": 1, "priority": 30, "event_type": "THCONDVAR"},
            {"timestamp_ns": 2000, "cpu": 0, "tid": 2, "priority": 10, "event_type": "THRUNNING"},
        ])
        inv = analyze_priority_inversions(inv_events)
        self.assertEqual(inv["count"], 0)

    def test_m06_m08_m09_m11_fixes(self) -> None:
        from qnx_kit_server.modules.m06_introspect.tools import qnx_slay_check
        from qnx_kit_server.modules.m08_image_sec.tools import qnx_ifs_audit
        from qnx_kit_server.modules.m09_inference.tools import qnx_ort_worker_check
        from qnx_kit_server.modules.m11_assurance.tools import qnx_ci_gate_eval

        self.assertFalse(qnx_slay_check("1")["safe_to_slay"])
        ifs_ok = qnx_ifs_audit("/boot/sys/procnto-smp-instr\n[+script]\n[perms=0660] /app\n")
        self.assertFalse(any(f["rule_id"] == "IFS-002" for f in ifs_ok["findings"]))
        self.assertFalse(qnx_ort_worker_check("/definitely/nonexistent/model.onnx")["rt_ready"])
        gate = qnx_ci_gate_eval({})
        self.assertFalse(gate["gate_passed"])

    def test_harnesses_and_bench_dry_replay(self) -> None:
        from harnesses._base.verify import verify_all
        from bench.runner import run_benchmark

        hv = verify_all()
        self.assertTrue(hv["all_passed"], hv)
        brep = run_benchmark(condition_key="C4", harness="antigravity", tasks_filter=["T01"], dry_run=False, replay=True)
        self.assertEqual(brep["mode"], "replay")
        self.assertEqual(brep["summary"]["pass_at_1"], 1.0)

    def test_wave_f_adapters_kev_and_matrix(self) -> None:
        from qnx_kit_server.modules.m04_build_run.tools import qnx_build
        from qnx_kit_server.modules.m05_evidence.tools import qnx_rt_capture_kev
        from bench.report_matrix import run_matrix

        with tempfile.TemporaryDirectory() as tmp:
            py_proj = Path(tmp) / "py_mod"
            py_proj.mkdir()
            (py_proj / "pyproject.toml").write_text("[project]\nname='qnx-demo'\n", encoding="utf-8")
            (py_proj / "demo.py").write_text("def ok():\n    return 42\n", encoding="utf-8")
            bres = qnx_build(str(py_proj))
            self.assertEqual(bres["status"], "ok", bres)

        kev_sample = "t:1000 c:0 p:1 tid:2 PRIO=20 THRUNNING\nt:6000 c:0 p:1 tid:2 PRIO=20 THREADY\n"
        kres = qnx_rt_capture_kev(traceprinter_text=kev_sample, target="qemu_x86_64")
        self.assertEqual(kres["status"], "ok", kres)
        self.assertEqual(kres["timing_grade"], "C")

        mres = run_matrix(condition_key="C4", replay=True, tasks_filter=["T01"])
        self.assertEqual(mres["harnesses_tested"], 7)
        self.assertTrue(all(r["pass_at_1"] == 1.0 for r in mres["matrix"]))

    def test_m09_decision_probe_tokenizer_and_adapter_scaffold(self) -> None:
        from qnx_kit_server.modules.m02_scaffold.tools import qnx_scaffold_project
        from qnx_kit_server.modules.m09_inference.tools import qnx_decision_probe, qnx_tokenizer_parity

        sc = qnx_scaffold_project("my_ptr_adapter", template="decision_adapter", dry_run=True)
        self.assertEqual(sc["status"], "ok", sc)
        self.assertIn("src/decision_adapter.cpp", sc["files"])
        self.assertIn("manifest/decision_manifest.yaml", sc["files"])

        bad_probe = qnx_decision_probe("http://127.0.0.1:8081/v1\r\nX-Injected: 1")
        self.assertEqual(bad_probe["status"], "error")

        with tempfile.TemporaryDirectory() as tmp:
            man = Path(tmp) / "decision_manifest.yaml"
            man.write_text(
                "allow_restricted_licenses: false\nmodels:\n  - id: laya\n    license: Apache-2.0\n  - id: lfm3\n    license: LFM-Open-1.0\n",
                encoding="utf-8",
            )
            pr = qnx_decision_probe("http://127.0.0.1:1/v1/systemone", manifest_path=str(man), timeout_sec=0.5)
            self.assertEqual(pr["status"], "unreachable")
            self.assertEqual(pr["fail_closed_verdict"], "DENY")
            self.assertIn("lfm3", pr["manifest"]["spdx_blocked_models"])

            tok = Path(tmp) / "tokenizer.json"
            tok.write_text('{"added_tokens":[{"id":0,"content":"<s>"}],"model":{"type":"Unigram","vocab":[["<s>",-1.0],["▁ok",-1.2]]}}', encoding="utf-8")
            tp = qnx_tokenizer_parity(str(tok), "Is this ok?")
            self.assertEqual(tp["status"], "ok")
            self.assertEqual(tp["tokenizer_kind"], "Unigram")
            self.assertEqual(tp["vocab_size"], 2)

    def test_harness_envelope_protocol_and_7_adapter_schemas(self) -> None:
        from hooks.policy import _protocol, h2_post_edit, h3_pre_shell, h6_rt_reminder
        from harnesses._base.renderer import build_hook_command
        from cli.qak.install import install_harness

        # H3 blocks nested tool_input.command and emits PreToolUse deny with exit code 2
        h3_payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "sudo rm -rf /"}}
        h3_res = h3_pre_shell.evaluate(h3_payload)
        self.assertEqual(h3_res["decision"], "block")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = _protocol.emit_hook_result(h3_payload, h3_res)
        self.assertEqual(rc, 2)
        h3_out = json.loads(buf.getvalue().strip())
        self.assertEqual(h3_out["hookSpecificOutput"]["permissionDecision"], "deny")

        # H2 catches R03 from nested tool_input
        h2_res = h2_post_edit.evaluate(
            {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": "isr.c", "content": "void f(){while(1){malloc(64);}}"}}
        )
        self.assertEqual(h2_res["decision"], "warn")
        self.assertEqual(h2_res["findings"][0]["rule_id"], "R03")

        # H6 injects RT_DISCIPLINE on deadline keywords
        h6_res = h6_rt_reminder.evaluate({"hook_event_name": "UserPromptSubmit", "prompt": "check 500us deadline jitter"})
        self.assertIn("RT_DISCIPLINE:", h6_res["injected_context"])

        # Cursor beforeShellExecution blocks with permission="deny" and exit code 2
        cur_payload = {"hook_event_name": "beforeShellExecution", "cursor_version": "3.34.23", "command": "sudo rm -rf /"}
        cur_res = h3_pre_shell.evaluate(cur_payload)
        cur_buf = io.StringIO()
        with redirect_stdout(cur_buf):
            cur_rc = _protocol.emit_hook_result(cur_payload, cur_res)
        self.assertEqual(cur_rc, 2)
        self.assertEqual(json.loads(cur_buf.getvalue().strip())["permission"], "deny")

        # Windows vs WSL hook command formatting
        self.assertTrue(build_hook_command("H1_session_start", "wsl").startswith("wsl.exe "))
        self.assertTrue(build_hook_command("H1_session_start", "windows").startswith("python "))

        # Install all 7 clients in a temp dir and validate client-native file paths
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            res = install_harness("all", host_os="wsl", dry_run=False, project_dir=tpath)
            self.assertEqual(res["status"], "ok", res)
            for rel in (
                ".mcp.json",
                ".claude/settings.json",
                ".codex/config.toml",
                ".codex/hooks.json",
                ".vscode/mcp.json",
                ".github/hooks/hooks.json",
                ".cursor/mcp.json",
                ".cursor/hooks.json",
                ".agents/plugins/qnx-agentic-kit/plugin.json",
                ".agents/plugins/qnx-agentic-kit/mcp_config.json",
                ".agents/plugins/qnx-agentic-kit/hooks.json",
                "opencode.json",
                ".gemini/settings.json",
            ):
                self.assertTrue((tpath / rel).is_file(), f"Missing {rel}")
            codex_hooks = json.loads((tpath / ".codex/hooks.json").read_text(encoding="utf-8"))
            self.assertIn("SessionStart", codex_hooks["hooks"])
            self.assertIn("PreToolUse", codex_hooks["hooks"])


if __name__ == "__main__":
    unittest.main()
