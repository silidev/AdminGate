"""Single-window tabbed Tkinter UI for unseen AdminGate actions and history."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from dataclasses import dataclass, field
from pathlib import Path
from tkinter import ttk
from typing import Any, Callable

from .ansi import configure_ansi_tags, ensure_ansi_tag, parse_ansi
from .audit import AuditEntry, load_recent_entries
from .highlight import configure_syntax_tags, tokenize_command
from .ipc import ConfirmRequest
from .review_bar import ReviewBanner
from .review_prompt import build_review_clipboard_text
from .win32_api import (
    flash_taskbar,
    get_toplevel_hwnd,
    hide_window,
    open_path,
    show_window_foreground,
    show_window_no_activate,
)


@dataclass
class _PendingConfirm:
    request: ConfirmRequest
    event: threading.Event
    approved: bool = False


@dataclass
class _TabState:
    conv_id: str
    title: str
    frame: ttk.Frame
    text: tk.Text
    confirm_bar: tk.Frame
    confirm_label: tk.Label
    unread_count: int = 0
    pending: _PendingConfirm | None = field(default=None)


class AdminGateWindow:
    """Tabbed unseen-actions and audit history window for AdminGate."""

    def __init__(
        self,
        audit_path: Path,
        show_without_focus: Callable[[], bool],
        on_state_change: Callable[[int, bool], None],
        review_state_path: Path | None = None,
    ) -> None:
        self._audit_path = audit_path
        self._review_state_path = review_state_path or (audit_path.parent / "review_state.json")
        self._show_without_focus = show_without_focus
        self._on_state_change = on_state_change
        self._queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._tabs: dict[str, _TabState] = {}

        self._root = tk.Tk()
        self._root.title("AdminGate – Admin-Protokoll")
        self._root.geometry("920x620")
        self._root.minsize(640, 420)
        self._root.protocol("WM_DELETE_WINDOW", self._on_close_button)

        self._review_banner = ReviewBanner(
            self._root,
            audit_path=self._audit_path,
            review_state_path=self._review_state_path,
        )
        self._review_banner.pack(fill=tk.X, padx=6, pady=(6, 0))

        self._notebook = ttk.Notebook(self._root)
        self._notebook.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        self._history_frame = ttk.Frame(self._notebook)
        self._history_text = self._build_history_tab(self._history_frame)
        self._notebook.add(self._history_frame, text="Verlauf")

        self._root.update_idletasks()
        self._hwnd = get_toplevel_hwnd(int(self._root.winfo_id()))
        hide_window(self._hwnd)

    def _build_history_tab(self, parent: ttk.Frame) -> tk.Text:
        bar = ttk.Frame(parent)
        bar.pack(fill=tk.X, padx=4, pady=4)
        ttk.Button(bar, text="Aktualisieren", command=self._refresh_history).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(bar, text="Log-Ordner öffnen", command=lambda: open_path(self._audit_path.parent)).pack(side=tk.LEFT, padx=(0, 6))
        text = self._create_scrolled_text(parent)
        copy_btn = ttk.Button(bar, text="Copy with Prompt")
        copy_btn.config(command=lambda b=copy_btn, t=text: self._copy_with_prompt("Verlauf", t, b))
        copy_btn.pack(side=tk.LEFT)
        return text

    def _create_scrolled_text(self, parent: ttk.Frame) -> tk.Text:
        container = ttk.Frame(parent)
        container.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        scroll = ttk.Scrollbar(container)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text = tk.Text(
            container, wrap=tk.WORD, font=("Consolas", 9),
            bg="#1e1e1e", fg="#d4d4d4", insertbackground="#d4d4d4",
            yscrollcommand=scroll.set, state=tk.DISABLED, padx=8, pady=6,
        )
        text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.config(command=text.yview)
        text.tag_configure("header", foreground="#9cdcfe", font=("Consolas", 9, "bold"))
        text.tag_configure("cmd", foreground="#dcdcaa")
        text.tag_configure("meta", foreground="#808080")
        text.tag_configure("ok", foreground="#4ec9b0", font=("Consolas", 9, "bold"))
        text.tag_configure("error", foreground="#f48771", font=("Consolas", 9, "bold"))
        text.tag_configure("warn", foreground="#cca700", font=("Consolas", 9, "bold"))
        text.tag_configure("stderr", foreground="#f48771")
        configure_syntax_tags(text)
        configure_ansi_tags(text)
        return text

    def enqueue(self, kind: str, payload: Any) -> None:
        """Thread-safe method to push UI events from IPC or tray threads."""
        self._queue.put((kind, payload))

    def request_confirmation(self, req: ConfirmRequest, timeout_seconds: int = 120) -> bool:
        """Block IPC worker thread until user approves or rejects in the UI."""
        pending = _PendingConfirm(request=req, event=threading.Event())
        self._queue.put(("confirm", pending))
        finished = pending.event.wait(timeout=float(timeout_seconds))
        if not finished:
            self._queue.put(("confirm_timeout", pending))
            return False
        return pending.approved

    def mainloop(self) -> None:
        """Start the Tkinter event loop."""
        self._refresh_history()
        self._review_banner.refresh()
        self._root.after(150, self._drain_queue)
        self._root.after(60000, self._schedule_banner_refresh)
        self._root.mainloop()

    def _schedule_banner_refresh(self) -> None:
        self._review_banner.refresh()
        self._root.after(60000, self._schedule_banner_refresh)

    def _on_close_button(self) -> None:
        hide_window(self._hwnd)

    def _drain_queue(self) -> None:
        try:
            while True:
                kind, payload = self._queue.get_nowait()
                if kind == "entry":
                    self._handle_entry(payload["entry"])
                elif kind == "confirm":
                    self._handle_confirm(payload)
                elif kind == "confirm_timeout":
                    self._clear_confirm_bar(payload.request.conversation_id)
                elif kind == "show_foreground":
                    self._refresh_history()
                    self._review_banner.refresh()
                    show_window_foreground(self._hwnd)
                elif kind == "quit":
                    self._root.quit()
                    return
        except queue.Empty:
            pass
        self._root.after(150, self._drain_queue)

    def _get_or_create_tab(self, conv_id: str, title: str) -> _TabState:
        if conv_id in self._tabs:
            tab = self._tabs[conv_id]
            if title and title != "Manuell / Extern":
                tab.title = title
            return tab

        frame = ttk.Frame(self._notebook)
        bar = ttk.Frame(frame)
        bar.pack(fill=tk.X, padx=4, pady=4)
        ttk.Button(
            bar, text="Tab als gesehen markieren",
            command=lambda cid=conv_id: self._dismiss_tab(cid),
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            bar, text="Alle gesehen & schließen",
            command=self._dismiss_all_tabs,
        ).pack(side=tk.LEFT, padx=(0, 6))
        copy_btn = ttk.Button(bar, text="Copy with Prompt")
        copy_btn.pack(side=tk.LEFT)

        confirm_bar = tk.Frame(frame, bg="#4a1d1d", padx=8, pady=6)
        confirm_label = tk.Label(
            confirm_bar, text="", bg="#4a1d1d", fg="#ffffff",
            justify=tk.LEFT, anchor="w", font=("Segoe UI", 9, "bold"),
        )
        confirm_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        btn_row = tk.Frame(confirm_bar, bg="#4a1d1d")
        btn_row.pack(side=tk.RIGHT)
        tk.Button(
            btn_row, text="Freigeben", bg="#2e7d32", fg="#ffffff",
            command=lambda cid=conv_id: self._resolve_confirm(cid, True),
        ).pack(side=tk.LEFT, padx=4)
        tk.Button(
            btn_row, text="Ablehnen", bg="#c62828", fg="#ffffff",
            command=lambda cid=conv_id: self._resolve_confirm(cid, False),
        ).pack(side=tk.LEFT)

        text = self._create_scrolled_text(frame)
        copy_btn.config(
            command=lambda cid=conv_id, b=copy_btn, t=text: self._copy_with_prompt(
                self._tabs[cid].title if cid in self._tabs else title, t, b
            )
        )
        insert_idx = max(0, self._notebook.index("end") - 1)
        self._notebook.insert(insert_idx, frame, text=title[:28])
        tab = _TabState(
            conv_id=conv_id, title=title, frame=frame,
            text=text, confirm_bar=confirm_bar, confirm_label=confirm_label,
        )
        self._tabs[conv_id] = tab
        self._notebook.select(frame)
        return tab

    def _update_tab_label(self, tab: _TabState) -> None:
        prefix = "⚠ " if tab.pending is not None else "● "
        short = tab.title[:24] + ("…" if len(tab.title) > 24 else "")
        self._notebook.tab(tab.frame, text=f"{prefix}{short} ({tab.unread_count})")

    def _notify_tray_state(self) -> None:
        unread = sum(t.unread_count for t in self._tabs.values())
        pending = any(t.pending is not None for t in self._tabs.values())
        self._on_state_change(unread, pending)

    def _reveal_window(self) -> None:
        if self._show_without_focus():
            show_window_no_activate(self._hwnd)
            flash_taskbar(self._hwnd)
        else:
            show_window_foreground(self._hwnd)

    def _handle_entry(self, entry: AuditEntry) -> None:
        tab = self._get_or_create_tab(entry.conversation_id, entry.conversation_title)
        tab.unread_count += 1
        self._append_entry_to_text(tab.text, entry)
        self._update_tab_label(tab)
        self._notebook.select(tab.frame)
        self._refresh_history()
        self._notify_tray_state()
        self._reveal_window()

    def _handle_confirm(self, pending: _PendingConfirm) -> None:
        req = pending.request
        tab = self._get_or_create_tab(req.conversation_id, req.conversation_title)
        tab.pending = pending
        tab.confirm_label.config(
            text=f"Destruktiver Befehl erkannt ({req.matched_pattern}):\n{req.command[:240]}"
        )
        tab.confirm_bar.pack(fill=tk.X, padx=4, pady=(0, 4), before=tab.text.master)
        self._update_tab_label(tab)
        self._notebook.select(tab.frame)
        self._notify_tray_state()
        self._reveal_window()

    def _resolve_confirm(self, conv_id: str, approved: bool) -> None:
        tab = self._tabs.get(conv_id)
        if not tab or tab.pending is None:
            return
        pending = tab.pending
        pending.approved = approved
        tab.pending = None
        tab.confirm_bar.pack_forget()
        pending.event.set()
        self._update_tab_label(tab)
        self._notify_tray_state()

    def _clear_confirm_bar(self, conv_id: str) -> None:
        tab = self._tabs.get(conv_id)
        if tab and tab.pending is not None:
            tab.pending = None
            tab.confirm_bar.pack_forget()
            self._update_tab_label(tab)
            self._notify_tray_state()

    def _dismiss_tab(self, conv_id: str) -> None:
        tab = self._tabs.pop(conv_id, None)
        if tab is None:
            return
        if tab.pending is not None:
            tab.pending.approved = False
            tab.pending.event.set()
        self._notebook.forget(tab.frame)
        tab.frame.destroy()
        self._notify_tray_state()
        if not self._tabs:
            hide_window(self._hwnd)

    def _dismiss_all_tabs(self) -> None:
        for conv_id in list(self._tabs.keys()):
            self._dismiss_tab(conv_id)

    def _copy_with_prompt(self, title: str, text_widget: tk.Text, button: ttk.Button) -> None:
        raw_log = text_widget.get("1.0", tk.END).strip()
        payload = build_review_clipboard_text(title, raw_log)
        self._root.clipboard_clear()
        self._root.clipboard_append(payload)
        self._root.update_idletasks()
        button.config(text="Kopiert ✓")
        self._root.after(
            1500,
            lambda b=button: b.winfo_exists() and b.config(text="Copy with Prompt"),
        )

    def _insert_ansi(self, widget: tk.Text, content: str, base_tags: tuple[str, ...] = ()) -> None:
        for chunk, sgr_tags in parse_ansi(content):
            resolved = tuple(ensure_ansi_tag(widget, tag) for tag in sgr_tags)
            tags = base_tags + resolved
            if tags:
                widget.insert(tk.END, chunk, tags)
            else:
                widget.insert(tk.END, chunk)

    def _append_entry_to_text(self, widget: tk.Text, entry: AuditEntry) -> None:
        status_tag = "ok" if entry.status == "ok" else ("warn" if entry.status in ("paused", "denied") else "error")
        widget.config(state=tk.NORMAL)
        widget.insert(tk.END, f"[{entry.timestamp}] ", "header")
        widget.insert(tk.END, f"{entry.status.upper()} (exit {entry.exit_code}, {entry.duration_ms} ms)\n", status_tag)
        widget.insert(tk.END, f"$ ({entry.shell}) ", "cmd")
        for chunk, tag in tokenize_command(entry.shell, entry.command):
            widget.insert(tk.END, chunk, tag)
        widget.insert(tk.END, "\n")
        if entry.working_dir:
            widget.insert(tk.END, f"cwd: {entry.working_dir}\n", "meta")
        if entry.stdout.strip():
            self._insert_ansi(widget, f"{entry.stdout.rstrip()}\n")
        if entry.stderr.strip():
            self._insert_ansi(widget, f"{entry.stderr.rstrip()}\n", ("stderr",))
        widget.insert(tk.END, "\n")
        widget.see(tk.END)
        widget.config(state=tk.DISABLED)

    def _refresh_history(self) -> None:
        entries = load_recent_entries(self._audit_path, limit=100)
        self._history_text.config(state=tk.NORMAL)
        self._history_text.delete("1.0", tk.END)
        self._history_text.config(state=tk.DISABLED)
        for entry in entries:
            self._append_entry_to_text(self._history_text, entry)
        self._review_banner.refresh()
