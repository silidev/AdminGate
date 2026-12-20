"""Elevated console-less entrypoint for AdminGate."""

from __future__ import annotations

import ctypes
import sys

from admin_gate.app import AdminGateApp
from admin_gate.win32_api import is_user_admin


def main() -> int:
    if not is_user_admin():
        ctypes.windll.user32.MessageBoxW(
            None,
            "AdminGate muss als Administrator gestartet werden.\n"
            "Bitte über die Aufgabenplanung ('AdminGate-Tray') oder das Startmenü starten.",
            "AdminGate – Adminrechte erforderlich",
            0x10,
        )
        return 1
    return AdminGateApp().run()


if __name__ == "__main__":
    sys.exit(main())
