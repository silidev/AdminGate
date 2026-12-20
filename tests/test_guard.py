"""Unit tests for admin_gate.guard."""

from __future__ import annotations

import unittest

from admin_gate.guard import DEFAULT_DESTRUCTIVE_PATTERNS, match_destructive


class TestGuard(unittest.TestCase):
    def test_matches_destructive_commands(self) -> None:
        samples = [
            "diskpart /s script.txt",
            "format D: /FS:NTFS",
            "bcdedit /set {default} safeboot minimal",
            r"reg delete HKLM\Software\Test /f",
            "shutdown /r /t 0",
            "Clear-Disk -Number 2",
        ]
        for cmd in samples:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(match_destructive(cmd, DEFAULT_DESTRUCTIVE_PATTERNS))

    def test_allows_harmless_commands(self) -> None:
        samples = [
            "Get-Service -Name Spooler",
            "Remove-Item C:\\Users\\example\\AppData\\Local\\Temp\\test.ps1 -Force",
            "Register-ScheduledTask -TaskName AdminGate-Tray",
            "reg query HKLM\\Software\\Microsoft",
        ]
        for cmd in samples:
            with self.subTest(cmd=cmd):
                self.assertIsNone(match_destructive(cmd, DEFAULT_DESTRUCTIVE_PATTERNS))


if __name__ == "__main__":
    unittest.main()
