"""Unit tests for admin_gate.highlight."""

from __future__ import annotations

import unittest

from admin_gate.highlight import tokenize_command


class TestHighlight(unittest.TestCase):
    def test_pwsh_tokenize_is_lossless_and_classifies_tokens(self) -> None:
        cmd = (
            "Get-ScheduledTask | Where-Object { $_.TaskName -match 'Dropbox|Dbx' } "
            "| ForEach-Object { [PSCustomObject]@{ Result=('0x{0:X8}' -f 0) } }"
        )
        tokens = tokenize_command("pwsh", cmd)
        self.assertEqual("".join(text for text, _ in tokens), cmd)
        self.assertIn(("Get-ScheduledTask", "syn_cmdlet"), tokens)
        self.assertIn(("$_.TaskName", "syn_var"), tokens)
        self.assertIn(("-match", "syn_op"), tokens)
        self.assertIn(("'Dropbox|Dbx'", "syn_string"), tokens)
        self.assertIn(("[PSCustomObject]", "syn_type"), tokens)
        self.assertIn(("0", "syn_num"), tokens)

    def test_pwsh_double_quoted_windows_path_and_param(self) -> None:
        cmd = 'Get-Item -Path "C:\\Program Files\\Dropbox\\" # comment'
        tokens = tokenize_command("pwsh", cmd)
        self.assertEqual("".join(text for text, _ in tokens), cmd)
        self.assertIn(("-Path", "syn_param"), tokens)
        self.assertIn(('"C:\\Program Files\\Dropbox\\"', "syn_string"), tokens)
        self.assertIn(("# comment", "syn_comment"), tokens)

    def test_cmd_tokenize_is_lossless(self) -> None:
        cmd = 'dir /b "%LOCALAPPDATA%\\AdminGate" && echo 0'
        tokens = tokenize_command("cmd", cmd)
        self.assertEqual("".join(text for text, _ in tokens), cmd)
        self.assertIn(("/b", "syn_param"), tokens)
        self.assertIn(('"%LOCALAPPDATA%\\AdminGate"', "syn_string"), tokens)
        self.assertIn(("&&", "syn_punct"), tokens)


if __name__ == "__main__":
    unittest.main()
