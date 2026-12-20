"""Main application coordinator for AdminGate."""

from __future__ import annotations

import os
import threading

from .config import (
    AdminGateConfig,
    ensure_config_file,
    get_audit_path,
    load_config,
    remove_server_info,
    save_config,
    write_server_info,
)
from .ipc import AdminGateServer
from .tray import AdminGateTrayThread
from .ui import AdminGateWindow
from .win32_api import ERROR_ALREADY_EXISTS, kernel32


class AdminGateApp:
    """Wires config, IPC server, tray icon thread, and tabbed UI window."""

    def __init__(self) -> None:
        self._config_path = ensure_config_file()
        self._audit_path = get_audit_path()
        self._config_lock = threading.Lock()
        self._config: AdminGateConfig = load_config(self._config_path)
        self._unread_count = 0
        self._pending_confirm = False

        self._window = AdminGateWindow(
            audit_path=self._audit_path,
            show_without_focus=lambda: self.get_config().show_window_without_focus,
            on_state_change=self._on_ui_state_change,
        )
        self._tray = AdminGateTrayThread(
            audit_path=self._audit_path,
            config_path=self._config_path,
            on_open_window=lambda: self._window.enqueue("show_foreground", None),
            on_toggle_enabled=self._toggle_enabled,
            on_exit=lambda: self._window.enqueue("quit", None),
        )
        self._server = AdminGateServer(
            get_config=self.get_config,
            audit_path=self._audit_path,
            confirm_callback=self._window.request_confirmation,
            event_callback=self._window.enqueue,
        )

    def get_config(self) -> AdminGateConfig:
        """Return the latest configuration (hot-reloading from disk if needed)."""
        with self._config_lock:
            self._config = load_config(self._config_path)
            return self._config

    def _toggle_enabled(self) -> None:
        with self._config_lock:
            cur = load_config(self._config_path)
            updated = AdminGateConfig(
                enabled=not cur.enabled,
                confirm_destructive=cur.confirm_destructive,
                destructive_patterns=cur.destructive_patterns,
                command_timeout_seconds=cur.command_timeout_seconds,
                max_output_bytes=cur.max_output_bytes,
                show_window_without_focus=cur.show_window_without_focus,
            )
            save_config(updated, self._config_path)
            self._config = updated
            enabled = updated.enabled
        self._tray.update_state(enabled, self._unread_count, self._pending_confirm)

    def _on_ui_state_change(self, unread_count: int, pending_confirm: bool) -> None:
        self._unread_count = unread_count
        self._pending_confirm = pending_confirm
        self._tray.update_state(self.get_config().enabled, unread_count, pending_confirm)

    def run(self) -> int:
        """Acquire single-instance mutex, start services, and run UI loop."""
        mutex = kernel32.CreateMutexW(None, True, "Local\\AdminGate_TrayMutex")
        if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            if mutex:
                kernel32.CloseHandle(mutex)
            return 0

        try:
            self._server.start()
            write_server_info(self._server.port, os.getpid(), self._server.token)
            self._tray.start()
            self._tray.update_state(self.get_config().enabled, 0, False)
            self._window.mainloop()
        finally:
            remove_server_info()
            self._server.stop()
            self._tray.stop()
            if mutex:
                kernel32.CloseHandle(mutex)
        return 0
