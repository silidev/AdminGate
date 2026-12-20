"""Clipboard prompt builder for independent AI security review of AdminGate logs."""

from __future__ import annotations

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
