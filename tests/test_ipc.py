"""Unit tests for admin_gate.ipc and admin_gate.client."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from admin_gate.audit import load_recent_entries
from admin_gate.client import run_remote_command
from admin_gate.config import AdminGateConfig, write_server_info
from admin_gate.ipc import AdminGateServer, ConfirmRequest


class TestIpc(unittest.TestCase):
    def test_execute_ok_and_invalid_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            audit_path = tmp_path / "audit.jsonl"
            server_path = tmp_path / "server.json"
            events: list[str] = []
            cfg = AdminGateConfig()

            server = AdminGateServer(
                get_config=lambda: cfg,
                audit_path=audit_path,
                event_callback=lambda kind, _payload: events.append(kind),
                token="valid-token",
            )
            server.start()
            try:
                write_server_info(server.port, 1234, "valid-token", server_path)
                resp = run_remote_command(
                    command="echo hello-admingate",
                    shell="cmd",
                    working_dir=tmp,
                    conversation_id="c-1",
                    conversation_title="UnitTest",
                    server_path=server_path,
                )
                self.assertEqual(resp["ok"], True)
                self.assertEqual(resp["exitCode"], 0)
                self.assertIn("hello-admingate", resp["stdout"])
                self.assertEqual(events, ["entry"])

                write_server_info(server.port, 1234, "wrong-token", server_path)
                bad = run_remote_command(
                    command="echo nope",
                    shell="cmd",
                    server_path=server_path,
                )
                self.assertEqual(bad["ok"], False)
                self.assertEqual(bad["exitCode"], 401)
            finally:
                server.stop()

    def test_paused_and_destructive_confirm_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            audit_path = tmp_path / "audit.jsonl"
            server_path = tmp_path / "server.json"
            state = {"cfg": AdminGateConfig(enabled=False), "approve": False}
            seen_confirm: list[ConfirmRequest] = []

            def confirm_cb(req: ConfirmRequest) -> bool:
                seen_confirm.append(req)
                return bool(state["approve"])

            server = AdminGateServer(
                get_config=lambda: state["cfg"],
                audit_path=audit_path,
                confirm_callback=confirm_cb,
                token="tok",
            )
            server.start()
            try:
                write_server_info(server.port, 1234, "tok", server_path)
                paused = run_remote_command(
                    command="echo paused",
                    shell="cmd",
                    server_path=server_path,
                )
                self.assertEqual(paused["exitCode"], 126)
                self.assertEqual(paused["status"], "paused")

                state["cfg"] = AdminGateConfig(enabled=True, confirm_destructive=True)
                state["approve"] = False
                denied = run_remote_command(
                    command="bcdedit /enum",
                    shell="cmd",
                    server_path=server_path,
                )
                self.assertEqual(denied["exitCode"], 1223)
                self.assertEqual(denied["status"], "denied")
                self.assertEqual(len(seen_confirm), 1)

                state["approve"] = True
                approved = run_remote_command(
                    command="echo bcdedit-mock & rem bcdedit",
                    shell="cmd",
                    server_path=server_path,
                )
                self.assertEqual(approved["exitCode"], 0)
                self.assertEqual(len(seen_confirm), 2)

                entries = load_recent_entries(audit_path, limit=10)
                self.assertEqual([e.status for e in entries], ["paused", "denied", "ok"])
            finally:
                server.stop()

    def test_file_script_logs_full_content_and_guards_destructive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            audit_path = tmp_path / "audit.jsonl"
            server_path = tmp_path / "server.json"
            ok_script = tmp_path / "ok.cmd"
            ok_script.write_text("@echo off\necho from-script-file\n", encoding="utf-8")
            bad_script = tmp_path / "bad.cmd"
            bad_script.write_text("@echo off\nbcdedit /enum\n", encoding="utf-8")
            missing_script = tmp_path / "missing.cmd"

            cfg = AdminGateConfig(enabled=True, confirm_destructive=True)
            seen_confirm: list[ConfirmRequest] = []

            def confirm_cb(req: ConfirmRequest) -> bool:
                seen_confirm.append(req)
                return False

            server = AdminGateServer(
                get_config=lambda: cfg,
                audit_path=audit_path,
                confirm_callback=confirm_cb,
                token="tok",
            )
            server.start()
            try:
                write_server_info(server.port, 1234, "tok", server_path)
                resp = run_remote_command(
                    file_path=str(ok_script),
                    shell="cmd",
                    working_dir=tmp,
                    server_path=server_path,
                )
                self.assertEqual(resp["exitCode"], 0)
                self.assertIn("from-script-file", resp["stdout"])

                denied = run_remote_command(
                    file_path=str(bad_script),
                    shell="cmd",
                    working_dir=tmp,
                    server_path=server_path,
                )
                self.assertEqual(denied["exitCode"], 1223)
                self.assertEqual(len(seen_confirm), 1)
                self.assertIn("bcdedit /enum", seen_confirm[0].command)

                run_remote_command(
                    file_path=str(missing_script),
                    shell="cmd",
                    working_dir=tmp,
                    server_path=server_path,
                )

                entries = load_recent_entries(audit_path, limit=10)
                self.assertEqual(len(entries), 3)
                self.assertIn("echo from-script-file", entries[0].command)
                self.assertIn("--- Script Content ---", entries[0].command)
                self.assertIn("bcdedit /enum", entries[1].command)
                self.assertIn("ADMINGATE_AUDIT_WARNING", entries[2].command)
            finally:
                server.stop()


if __name__ == "__main__":
    unittest.main()
