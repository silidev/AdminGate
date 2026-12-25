"""Unit tests for admin_gate.review_state."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from admin_gate.audit import AuditEntry
from admin_gate.review_state import (
    ReviewState,
    format_duration_de,
    format_size_de,
    get_unreviewed_entries,
    load_review_state,
    mark_entries_reviewed,
    save_review_state,
    summarize_unreviewed,
)


def _entry(idx: int, ts: str) -> AuditEntry:
    return AuditEntry(
        id=f"id-{idx}",
        timestamp=ts,
        conversation_id="conv-1",
        conversation_title="Test",
        shell="pwsh",
        command=f"echo {idx}",
        working_dir="C:\\Temp",
        status="ok",
        exit_code=0,
        duration_ms=15,
        stdout=f"{idx}\n",
        stderr="",
    )


class TestReviewState(unittest.TestCase):
    def test_load_and_save_roundtrip_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review_state.json"
            self.assertEqual(load_review_state(path), ReviewState())

            path.write_text("{corrupt", encoding="utf-8")
            self.assertEqual(load_review_state(path), ReviewState())

            state = ReviewState(
                last_reviewed_id="id-5",
                last_reviewed_timestamp="2026-12-25T10:00:00+01:00",
                last_reviewed_at="2026-12-25T11:00:00+01:00",
            )
            save_review_state(state, path)
            self.assertEqual(load_review_state(path), state)

    def test_get_unreviewed_entries_and_mark_reviewed(self) -> None:
        entries = [
            _entry(1, "2026-12-25T10:00:00+01:00"),
            _entry(2, "2026-12-25T10:05:00+01:00"),
            _entry(3, "2026-12-25T10:10:00+01:00"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "review_state.json"
            self.assertEqual(
                [e.id for e in get_unreviewed_entries(entries, ReviewState())],
                ["id-1", "id-2", "id-3"],
            )

            now = datetime(2026, 12, 25, 10, 15, tzinfo=timezone.utc)
            saved = mark_entries_reviewed(entries[:2], state_path, now=now)
            self.assertEqual(saved.last_reviewed_id, "id-2")
            self.assertEqual([e.id for e in get_unreviewed_entries(entries, saved)], ["id-3"])

            mark_entries_reviewed(entries, state_path, now=now)
            reloaded = load_review_state(state_path)
            self.assertEqual(get_unreviewed_entries(entries, reloaded), [])

            # Fallback to timestamp when matching ID is absent (e.g. rotated log)
            rotated = [_entry(4, "2026-12-25T10:20:00+01:00")]
            self.assertEqual([e.id for e in get_unreviewed_entries(rotated, reloaded)], ["id-4"])

            # Empty mark_entries_reviewed keeps existing state
            unchanged = mark_entries_reviewed([], state_path, now=now)
            self.assertEqual(unchanged, reloaded)

    def test_summarize_and_formatters(self) -> None:
        entries = [
            _entry(1, "2026-12-25T10:00:00+01:00"),
            _entry(2, "2026-12-25T12:00:00+01:00"),
        ]
        now = datetime.fromisoformat("2026-12-25T13:15:00+01:00")
        summary = summarize_unreviewed(
            entries,
            payload_bytes=2048,
            state=ReviewState(last_reviewed_at="2026-12-25T09:00:00+01:00"),
            now=now,
        )
        self.assertEqual(summary.count, 2)
        self.assertEqual(summary.total_bytes, 2048)
        self.assertEqual(summary.age_seconds, 3 * 3600 + 15 * 60)
        self.assertEqual(format_duration_de(summary.age_seconds), "3 Std. 15 Min.")
        self.assertEqual(format_duration_de(30), "< 1 Min.")
        self.assertEqual(format_duration_de(120), "2 Min.")
        self.assertEqual(format_duration_de(25 * 3600), "1 Tag 1 Std.")
        self.assertEqual(format_size_de(512), "512 B")
        self.assertEqual(format_size_de(1536), "1,5 KB")
        self.assertEqual(format_size_de(2 * 1024 * 1024), "2,0 MB")


if __name__ == "__main__":
    unittest.main()
