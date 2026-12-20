"""Unit tests for admin_gate.config."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from admin_gate.config import (
    AdminGateConfig,
    ensure_config_file,
    load_config,
    read_server_info,
    remove_server_info,
    save_config,
    write_server_info,
)


class TestConfig(unittest.TestCase):
    def test_load_defaults_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(Path(tmp) / "missing.json")
            self.assertEqual(cfg.enabled, True)
            self.assertEqual(cfg.confirm_destructive, True)
            self.assertEqual(cfg.command_timeout_seconds, 600)
            self.assertEqual(cfg.show_window_without_focus, True)

    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            ensure_config_file(path)
            custom = AdminGateConfig(
                enabled=False,
                confirm_destructive=False,
                destructive_patterns=[r"\bdiskpart\b"],
                command_timeout_seconds=120,
                max_output_bytes=8192,
                show_window_without_focus=False,
            )
            save_config(custom, path)
            loaded = load_config(path)
            self.assertEqual(loaded, custom)

    def test_server_info_roundtrip_and_remove(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "server.json"
            write_server_info(54321, 999, "secret-token", path)
            info = read_server_info(path)
            self.assertIsNotNone(info)
            assert info is not None
            self.assertEqual(info.port, 54321)
            self.assertEqual(info.pid, 999)
            self.assertEqual(info.token, "secret-token")
            remove_server_info(path)
            self.assertIsNone(read_server_info(path))


if __name__ == "__main__":
    unittest.main()
