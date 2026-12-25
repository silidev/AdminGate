"""Unit tests for admin_gate.ansi."""

from __future__ import annotations

import unittest

from admin_gate.ansi import parse_ansi, strip_ansi


class TestAnsi(unittest.TestCase):
    def test_parse_sgr_bold_green_and_reset(self) -> None:
        raw = "\x1b[32;1mProcessId        : \x1b[0m14940"
        spans = parse_ansi(raw)
        self.assertEqual(
            spans,
            [
                ("ProcessId        : ", ("ansi_fg_#0dbc79", "ansi_bold")),
                ("14940", ()),
            ],
        )

    def test_strip_ansi_removes_sgr_osc_and_csi(self) -> None:
        raw = "\x1b]0;Title\x07\x1b[2J\x1b[31;1mError\x1b[0m: done\r\n"
        self.assertEqual(strip_ansi(raw), "Error: done\n")

    def test_parse_256_and_truecolor(self) -> None:
        raw = "\x1b[38;5;196mA\x1b[38;2;16;32;48mB\x1b[0mC"
        spans = parse_ansi(raw)
        self.assertEqual(
            spans,
            [
                ("A", ("ansi_fg_#ff0000",)),
                ("B", ("ansi_fg_#102030",)),
                ("C", ()),
            ],
        )

    def test_parse_reverse_and_dim(self) -> None:
        raw = "\x1b[2mdim\x1b[22;7mrev\x1b[0m"
        spans = parse_ansi(raw)
        self.assertEqual(
            spans,
            [
                ("dim", ("ansi_dim",)),
                ("rev", ("ansi_fg_#1e1e1e", "ansi_bg_#d4d4d4")),
            ],
        )


if __name__ == "__main__":
    unittest.main()
