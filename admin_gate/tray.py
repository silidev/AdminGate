"""Win32 system tray icon controller thread for AdminGate."""

from __future__ import annotations

import ctypes
import threading
import uuid
from ctypes import wintypes
from pathlib import Path
from typing import Callable

from .icons import create_state_icon, destroy_icon
from .win32_api import (
    MF_CHECKED,
    MF_GRAYED,
    MF_SEPARATOR,
    MF_STRING,
    NIF_GUID,
    NIF_ICON,
    NIF_MESSAGE,
    NIF_TIP,
    NIM_ADD,
    NIM_DELETE,
    NIM_MODIFY,
    NOTIFYICONDATAW,
    TPM_RETURNCMD,
    TPM_RIGHTBUTTON,
    WM_CLOSE,
    WM_CONTEXTMENU,
    WM_DESTROY,
    WM_LBUTTONUP,
    WM_RBUTTONUP,
    WM_TRAYICON,
    WM_UPDATE_TRAY,
    WNDCLASSEXW,
    WNDPROC,
    kernel32,
    open_path,
    promote_tray_icon,
    shell32,
    user32,
)

_CMD_OPEN_WINDOW = 1001
_CMD_TOGGLE_ENABLED = 1002
_CMD_OPEN_AUDIT = 1003
_CMD_OPEN_CONFIG = 1004
_CMD_EXIT = 1005
_TRAY_GUID = uuid.UUID("{E7B3C914-5D21-4F8A-9A0B-3C4D5E6F7A81}")


class AdminGateTrayThread:
    """Runs the Win32 tray icon message loop on a dedicated daemon thread."""

    def __init__(
        self,
        audit_path: Path,
        config_path: Path,
        on_open_window: Callable[[], None],
        on_toggle_enabled: Callable[[], None],
        on_exit: Callable[[], None],
    ) -> None:
        self._audit_path = audit_path
        self._config_path = config_path
        self._on_open_window = on_open_window
        self._on_toggle_enabled = on_toggle_enabled
        self._on_exit = on_exit

        self._lock = threading.Lock()
        self._enabled = True
        self._unread_count = 0
        self._pending_confirm = False
        self._use_guid = True

        self._hwnd: int = 0
        self._icons: dict[str, int] = {}
        self._taskbar_created_msg = user32.RegisterWindowMessageW("TaskbarCreated")
        self._wndproc_ref = WNDPROC(self._wndproc)
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Start the tray thread and wait briefly for HWND creation."""
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="AdminGateTray", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=3.0)

    def stop(self) -> None:
        """Destroy the tray window and stop the thread."""
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_DESTROY, 0, 0)
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def update_state(self, enabled: bool, unread_count: int, pending_confirm: bool) -> None:
        """Update tray icon and tooltip from any thread."""
        with self._lock:
            self._enabled = enabled
            self._unread_count = unread_count
            self._pending_confirm = pending_confirm
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_UPDATE_TRAY, 0, 0)

    def _icon_key(self) -> str:
        with self._lock:
            if not self._enabled:
                return "paused"
            if self._pending_confirm:
                return "confirm"
            if self._unread_count > 0:
                return "unread"
            return "active"

    def _tooltip_text(self) -> str:
        with self._lock:
            if not self._enabled:
                return "AdminGate: Pausiert"
            if self._pending_confirm:
                return "AdminGate: Bestätigung erforderlich!"
            if self._unread_count > 0:
                return f"AdminGate: Aktiv ({self._unread_count} ungesehen)"
            return "AdminGate: Aktiv (Admin)"

    def _build_nid(self, flags: int) -> NOTIFYICONDATAW:
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self._hwnd
        nid.uID = 1
        nid.uFlags = flags | (NIF_GUID if self._use_guid else 0)
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self._icons[self._icon_key()]
        nid.szTip = self._tooltip_text()[:127]
        if self._use_guid:
            nid.guidItem = (ctypes.c_byte * 16).from_buffer_copy(_TRAY_GUID.bytes_le)
        return nid

    def _add_tray_icon(self) -> bool:
        """Register the tray icon, clearing any orphaned NIF_GUID or falling back."""
        if self._use_guid:
            stale = self._build_nid(0)
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(stale))
        nid = self._build_nid(NIF_MESSAGE | NIF_ICON | NIF_TIP)
        ok = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
        if not ok and self._use_guid:
            self._use_guid = False
            nid = self._build_nid(NIF_MESSAGE | NIF_ICON | NIF_TIP)
            ok = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
        return ok

    def _refresh_icon(self) -> None:
        nid = self._build_nid(NIF_ICON | NIF_TIP)
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def _show_context_menu(self) -> None:
        with self._lock:
            enabled = self._enabled
            unread = self._unread_count
        status = f"Status: {'Aktiv' if enabled else 'Pausiert'}"
        if unread > 0:
            status += f" ({unread} ungesehen)"

        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING | MF_GRAYED, 0, status)
        user32.AppendMenuW(menu, MF_STRING, _CMD_OPEN_WINDOW, "Fenster öffnen")
        toggle_flags = MF_STRING | (MF_CHECKED if enabled else 0)
        user32.AppendMenuW(menu, toggle_flags, _CMD_TOGGLE_ENABLED, "AdminGate aktiv")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, _CMD_OPEN_AUDIT, "Audit-Log öffnen")
        user32.AppendMenuW(menu, MF_STRING, _CMD_OPEN_CONFIG, "config.json öffnen")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, _CMD_EXIT, "Beenden")

        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self._hwnd)
        cmd = user32.TrackPopupMenu(
            menu, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, self._hwnd, None
        )
        user32.DestroyMenu(menu)

        if cmd == _CMD_OPEN_WINDOW:
            self._on_open_window()
        elif cmd == _CMD_TOGGLE_ENABLED:
            self._on_toggle_enabled()
        elif cmd == _CMD_OPEN_AUDIT:
            self._audit_path.parent.mkdir(parents=True, exist_ok=True)
            if not self._audit_path.exists():
                self._audit_path.write_text("", encoding="utf-8")
            open_path(self._audit_path)
        elif cmd == _CMD_OPEN_CONFIG:
            open_path(self._config_path)
        elif cmd == _CMD_EXIT:
            self._on_exit()

    def _wndproc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == self._taskbar_created_msg:
            self._add_tray_icon()
            return 0
        if msg == WM_CLOSE:
            self._on_exit()
            return 0
        if msg == WM_UPDATE_TRAY:
            self._refresh_icon()
            return 0
        if msg == WM_TRAYICON:
            if lparam == WM_LBUTTONUP:
                self._on_open_window()
            elif lparam in (WM_RBUTTONUP, WM_CONTEXTMENU):
                self._show_context_menu()
            return 0
        if msg == WM_DESTROY:
            nid = self._build_nid(0)
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            user32.PostQuitMessage(0)
            return 0
        return int(user32.DefWindowProcW(hwnd, msg, wparam, lparam))

    def _run(self) -> None:
        self._icons = {
            kind: create_state_icon(kind) for kind in ("active", "unread", "confirm", "paused")
        }
        cls_name = "AdminGateTrayWindow"
        wc = WNDCLASSEXW(
            cbSize=ctypes.sizeof(WNDCLASSEXW),
            lpfnWndProc=self._wndproc_ref,
            hInstance=kernel32.GetModuleHandleW(None),
            lpszClassName=cls_name,
        )
        user32.RegisterClassExW(ctypes.byref(wc))
        self._hwnd = user32.CreateWindowExW(
            0, cls_name, cls_name, 0, 0, 0, 0, 0, None, None, wc.hInstance, None
        )
        self._add_tray_icon()
        promote_tray_icon("AdminGate")
        self._ready.set()

        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            for icon in self._icons.values():
                destroy_icon(icon)
            self._icons.clear()
            self._hwnd = 0
