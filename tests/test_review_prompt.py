"""Unit tests for admin_gate.review_prompt."""

from __future__ import annotations

import unittest

from admin_gate.review_prompt import REVIEW_PROMPT_HEADER, build_review_clipboard_text


class TestReviewPrompt(unittest.TestCase):
    def test_build_review_clipboard_text_includes_prompt_title_and_log(self) -> None:
        result = build_review_clipboard_text("Mein Tab", "  [2026-12-20] OK (exit 0)\n$ whoami  ")
        self.assertIn(REVIEW_PROMPT_HEADER, result)
        self.assertIn("--- Protokoll (Mein Tab) ---", result)
        self.assertIn("[2026-12-20] OK (exit 0)\n$ whoami", result)
        self.assertEqual(result.endswith("\n"), True)


if __name__ == "__main__":
    unittest.main()
