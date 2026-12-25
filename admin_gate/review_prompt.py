"""Clipboard prompt builder for independent AI security review of AdminGate logs."""

from __future__ import annotations

from .ansi import strip_ansi
from .audit import AuditEntry

REVIEW_PROMPT_HEADER = (
    "Bitte überprüfe die folgenden auf meinem Windows-PC mit Administratorrechten "
    "ausgeführten Befehle und deren Ausgaben unabhängig auf Sicherheit und Plausibilität.\n"
    "Prüfe insbesondere:\n"
    "1. Sieht etwas verdächtig, riskant oder destruktiv aus (z. B. Datenverlust, "
    "unerwünschte System-/Registry-Änderungen, Persistenz/Hintertüren, Datenabfluss)?\n"
    "2. Passen Befehl, Arbeitsverzeichnis und Ausgabe zusammen?\n"
    "3. Falls etwas auffällig ist: Erkläre das Risiko konkret und nenne Schritte zur Behebung.\n\n"
    "Beginne deine Antwort mit einer klaren Kurzeinschätzung: **OK**, **Prüfen** oder **Gefährlich**."
)


def build_review_clipboard_text(tab_title: str, log_text: str) -> str:
    """Combine the security-review prompt with the given tab log text."""
    clean_title = tab_title.strip() or "AdminGate"
    clean_log = log_text.strip()
    return f"{REVIEW_PROMPT_HEADER}\n\n--- Protokoll ({clean_title}) ---\n{clean_log}\n"


def format_entry_for_review(entry: AuditEntry) -> str:
    """Format a single AuditEntry as plain text with ANSI escapes stripped."""
    conv = entry.conversation_title.strip() or "Manuell / Extern"
    lines = [
        f"[{entry.timestamp}] {entry.status.upper()} "
        f"(exit {entry.exit_code}, {entry.duration_ms} ms) | {conv}",
        f"$ ({entry.shell}) {entry.command}",
    ]
    if entry.working_dir:
        lines.append(f"cwd: {entry.working_dir}")
    stdout = strip_ansi(entry.stdout).strip()
    if stdout:
        lines.append(stdout)
    stderr = strip_ansi(entry.stderr).strip()
    if stderr:
        lines.append(f"[stderr]\n{stderr}")
    return "\n".join(lines)


def build_unreviewed_clipboard_text(entries: list[AuditEntry]) -> str:
    """Combine the security-review prompt with all unreviewed audit entries."""
    count = len(entries)
    label = "1 Eintrag" if count == 1 else f"{count} Einträge"
    body = "\n\n".join(format_entry_for_review(e) for e in entries)
    return f"{REVIEW_PROMPT_HEADER}\n\n--- Ungeprüfte Admin-Befehle ({label}) ---\n{body}\n"
