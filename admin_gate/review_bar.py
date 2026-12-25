"""Persistent AI-review accumulator banner with Copy-and-Mark-Reviewed button."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

from .audit import load_all_entries
from .review_prompt import build_unreviewed_clipboard_text
from .review_state import (
    _seconds_between,
    format_duration_de,
    format_size_de,
    get_unreviewed_entries,
    load_review_state,
    mark_entries_reviewed,
    summarize_unreviewed,
)

_BUTTON_TEXT = "📋 KI-Check kopieren"
_INFO_TITLE = "Info: KI-Check kopieren"
_INFO_TEXT = (
    "Was macht dieser Button?\n\n"
    "1. Sammelt alle Admin-Befehle inklusive Ausgaben, die seit dem letzten Check "
    "neu ausgeführt wurden.\n"
    "2. Fügt automatisch einen Sicherheits-Prüfprompt hinzu und kopiert alles in "
    "die Zwischenablage.\n"
    "3. Markiert die kopierten Einträge dauerhaft als geprüft, sodass sie beim "
    "nächsten Kopieren nicht erneut enthalten sind.\n\n"
    "Tipp: Füge den kopierten Text in eine unabhängige KI (z. B. Claude, ChatGPT "
    "oder Gemini) ein, um eine zweite Meinung zur Sicherheit einzuholen."
)


class ReviewBanner(tk.Frame):
    """Header card showing unreviewed command count/size/age and copy controls."""

    def __init__(
        self,
        parent: tk.Misc,
        audit_path: Path,
        review_state_path: Path,
    ) -> None:
        super().__init__(
            parent,
            bg="#252526",
            highlightbackground="#3c3c3c",
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        self._audit_path = audit_path
        self._review_state_path = review_state_path
        self._feedback_after_id: str | None = None

        left = tk.Frame(self, bg="#252526")
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(
            left,
            text="KI-Sicherheitsprüfung",
            bg="#252526",
            fg="#ffffff",
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(fill=tk.X)

        self._status_label = tk.Label(
            left,
            text="",
            bg="#252526",
            fg="#d4d4d4",
            font=("Segoe UI", 9),
            anchor="w",
        )
        self._status_label.pack(fill=tk.X, pady=(2, 0))

        right = tk.Frame(self, bg="#252526")
        right.pack(side=tk.RIGHT, padx=(12, 0))

        self._copy_btn = tk.Button(
            right,
            text=_BUTTON_TEXT,
            font=("Segoe UI", 10, "bold"),
            bg="#0e639c",
            fg="#ffffff",
            activebackground="#1177bb",
            activeforeground="#ffffff",
            disabledforeground="#888888",
            relief=tk.FLAT,
            padx=14,
            pady=6,
            cursor="hand2",
            command=self._on_copy_click,
        )
        self._copy_btn.pack(side=tk.LEFT)

        self._info_btn = tk.Button(
            right,
            text="ⓘ",
            font=("Segoe UI", 11, "bold"),
            bg="#3c3c3c",
            fg="#ffffff",
            activebackground="#505050",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=8,
            pady=5,
            cursor="hand2",
            command=self._on_info_click,
        )
        self._info_btn.pack(side=tk.LEFT, padx=(6, 0))

        self.refresh()

    def refresh(self) -> None:
        """Recompute unreviewed summary from disk and update banner labels."""
        entries = load_all_entries(self._audit_path)
        state = load_review_state(self._review_state_path)
        unreviewed = get_unreviewed_entries(entries, state)
        payload_bytes = (
            len(build_unreviewed_clipboard_text(unreviewed).encode("utf-8"))
            if unreviewed
            else 0
        )
        now = datetime.now().astimezone()
        summary = summarize_unreviewed(unreviewed, payload_bytes, state, now=now)

        if summary.count > 0:
            noun = "1 ungeprüfter Befehl" if summary.count == 1 else f"{summary.count} ungeprüfte Befehle"
            size_str = format_size_de(summary.total_bytes)
            age_str = format_duration_de(summary.age_seconds)
            self._status_label.config(
                text=f"{noun} · ≈ {size_str} · seit {age_str}",
                fg="#f0c674",
            )
            if self._feedback_after_id is None:
                self._copy_btn.config(state=tk.NORMAL, bg="#0e639c", cursor="hand2")
        else:
            status = "Alles geprüft ✓"
            if summary.last_reviewed_at:
                elapsed = _seconds_between(summary.last_reviewed_at, now)
                if elapsed is not None:
                    status += f" · letzter Check vor {format_duration_de(elapsed)}"
            self._status_label.config(text=status, fg="#4ec9b0")
            if self._feedback_after_id is None:
                self._copy_btn.config(state=tk.DISABLED, bg="#333333", cursor="arrow")

    def _on_copy_click(self) -> None:
        entries = load_all_entries(self._audit_path)
        state = load_review_state(self._review_state_path)
        unreviewed = get_unreviewed_entries(entries, state)
        if not unreviewed:
            self.refresh()
            return

        payload = build_unreviewed_clipboard_text(unreviewed)
        root = self.winfo_toplevel()
        root.clipboard_clear()
        root.clipboard_append(payload)
        root.update_idletasks()

        mark_entries_reviewed(unreviewed, self._review_state_path)

        if self._feedback_after_id is not None:
            self.after_cancel(self._feedback_after_id)
        self._copy_btn.config(text="Kopiert & markiert ✓", bg="#2e7d32", state=tk.NORMAL)
        self._feedback_after_id = self.after(1800, self._reset_copy_button)

    def _reset_copy_button(self) -> None:
        self._feedback_after_id = None
        if self.winfo_exists():
            self._copy_btn.config(text=_BUTTON_TEXT)
            self.refresh()

    def _on_info_click(self) -> None:
        state = load_review_state(self._review_state_path)
        extra = f"\n\nLetzter Check: {state.last_reviewed_at}" if state.last_reviewed_at else ""
        messagebox.showinfo(_INFO_TITLE, f"{_INFO_TEXT}{extra}", parent=self.winfo_toplevel())
