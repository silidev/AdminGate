"""Unit tests for admin_gate.audit."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from admin_gate.audit import AuditEntry, append_audit_entry, load_all_entries, load_recent_entries


class TestAudit(unittest.TestCase):
    def test_append_and_load_recent_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "audit.jsonl"
            for idx in range(5):
                append_audit_entry(
                    AuditEntry(
                        id=f"id-{idx}",
                        timestamp=f"2026-12-20T12:00:0{idx}+01:00",
                        conversation_id="conv-1",
                        conversation_title="Test",
                        shell="pwsh",
                        command=f"echo {idx}",
                        working_dir=tmp,
                        status="ok",
                        exit_code=0,
                        duration_ms=10 + idx,
                        stdout=f"{idx}\n",
                        stderr="",
                    ),
                    path,
                )
            recent = load_recent_entries(path, limit=3)
            self.assertEqual(len(recent), 3)
            self.assertEqual([e.id for e in recent], ["id-2", "id-3", "id-4"])
            all_entries = load_all_entries(path)
            self.assertEqual(len(all_entries), 5)
            self.assertEqual([e.id for e in all_entries], [f"id-{i}" for i in range(5)])


if __name__ == "__main__":
    unittest.main()
