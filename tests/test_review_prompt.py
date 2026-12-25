"""Unit tests for admin_gate.review_prompt."""

from __future__ import annotations

import unittest

from admin_gate.audit import AuditEntry
from admin_gate.review_prompt import (
    REVIEW_PROMPT_HEADER,
    build_review_clipboard_text,
    build_unreviewed_clipboard_text,
)


class TestReviewPrompt(unittest.TestCase):
    def test_build_review_clipboard_text_includes_prompt_title_and_log(self) -> None:
        result = build_review_clipboard_text("Mein Tab", "  [2026-12-20] OK (exit 0)\n$ whoami  ")
        self.assertIn(REVIEW_PROMPT_HEADER, result)
        self.assertIn("--- Protokoll (Mein Tab) ---", result)
        self.assertIn("[2026-12-20] OK (exit 0)\n$ whoami", result)
        self.assertEqual(result.endswith("\n"), True)

    def test_build_unreviewed_clipboard_text_strips_ansi_and_counts(self) -> None:
        e1 = AuditEntry(
            id="id-1",
            timestamp="2026-12-25T10:00:00+01:00",
            conversation_id="conv-1",
            conversation_title="Fix Task",
            shell="pwsh",
            command="Get-Date",
            working_dir="C:\\Work",
            status="ok",
            exit_code=0,
            duration_ms=42,
            stdout="\x1b[32mGreen\x1b[0m\n",
            stderr="",
        )
        single = build_unreviewed_clipboard_text([e1])
        self.assertIn("--- Ungeprüfte Admin-Befehle (1 Eintrag) ---", single)
        self.assertIn("Fix Task", single)
        self.assertIn("Green", single)
        self.assertNotIn("\x1b[32m", single)

        e2 = AuditEntry(
            id="id-2",
            timestamp="2026-12-25T10:05:00+01:00",
            conversation_id="conv-2",
            conversation_title="",
            shell="cmd",
            command="dir",
            working_dir="",
            status="error",
            exit_code=1,
            duration_ms=10,
            stdout="",
            stderr="fail\n",
        )
        multi = build_unreviewed_clipboard_text([e1, e2])
        self.assertIn("--- Ungeprüfte Admin-Befehle (2 Einträge) ---", multi)
        self.assertIn("Manuell / Extern", multi)
        self.assertIn("[stderr]\nfail", multi)


if __name__ == "__main__":
    unittest.main()
