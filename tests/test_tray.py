"""Unit tests for admin_gate.tray registration and NIF_GUID fallback."""

from __future__ import annotations

import ctypes
import unittest
from pathlib import Path
from unittest.mock import patch

from admin_gate.tray import AdminGateTrayThread
from admin_gate.win32_api import NIF_GUID, NIM_ADD, NIM_DELETE, NOTIFYICONDATAW


def _make_tray() -> AdminGateTrayThread:
    tray = AdminGateTrayThread(
        audit_path=Path("audit.jsonl"),
        config_path=Path("config.json"),
        on_open_window=lambda: None,
        on_toggle_enabled=lambda: None,
        on_exit=lambda: None,
    )
    tray._hwnd = 12345
    tray._icons = {"active": 1, "unread": 2, "confirm": 3, "paused": 4}
    return tray


class TestTrayRegistration(unittest.TestCase):
    def test_add_tray_icon_clears_stale_guid_then_adds(self) -> None:
        tray = _make_tray()
        calls: list[tuple[int, int]] = []

        def fake_notify(msg: int, nid_ptr: object) -> int:
            nid = ctypes.cast(nid_ptr, ctypes.POINTER(NOTIFYICONDATAW)).contents
            calls.append((msg, nid.uFlags))
            return 1

        with patch("admin_gate.tray.shell32.Shell_NotifyIconW", side_effect=fake_notify):
            ok = tray._add_tray_icon()

        self.assertTrue(ok)
        self.assertTrue(tray._use_guid)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0], NIM_DELETE)
        self.assertTrue(calls[0][1] & NIF_GUID)
        self.assertEqual(calls[1][0], NIM_ADD)
        self.assertTrue(calls[1][1] & NIF_GUID)

    def test_add_tray_icon_falls_back_when_guid_add_fails(self) -> None:
        tray = _make_tray()
        calls: list[tuple[int, int]] = []

        def fake_notify(msg: int, nid_ptr: object) -> int:
            nid = ctypes.cast(nid_ptr, ctypes.POINTER(NOTIFYICONDATAW)).contents
            calls.append((msg, nid.uFlags))
            if msg == NIM_ADD and (nid.uFlags & NIF_GUID):
                return 0
            return 1

        with patch("admin_gate.tray.shell32.Shell_NotifyIconW", side_effect=fake_notify):
            ok = tray._add_tray_icon()

        self.assertTrue(ok)
        self.assertFalse(tray._use_guid)
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[0][0], NIM_DELETE)
        self.assertEqual(calls[1][0], NIM_ADD)
        self.assertTrue(calls[1][1] & NIF_GUID)
        self.assertEqual(calls[2][0], NIM_ADD)
        self.assertFalse(calls[2][1] & NIF_GUID)


if __name__ == "__main__":
    unittest.main()
