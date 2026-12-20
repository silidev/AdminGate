# AdminGate (`AGA`)

## Motivation

Viele Aufgaben auf Windows brauchen kurz Administratorrechte. Statt jedes Mal einen UAC-Dialog wegzuklicken, ohne den eigentlichen Befehl zu sehen oder später nachlesen zu können, läuft **AdminGate** einmalig mit Adminrechten im System-Tray. Jede Aktion wird vollständig protokolliert und noch ungesehene Ausführungen erscheinen übersichtlich in einem einzigen Fenster – getrennt nach Konversation.

## Bedienung

- **System-Tray:**
  - **Linksklick:** Öffnet das Protokollfenster im Vordergrund.
  - **Rechtsklick:** Menü für `Fenster öffnen`, `AdminGate aktiv` (Pause/Aktiv-Schalter), `Audit-Log öffnen`, `config.json öffnen` und `Beenden`.
  - **Icon-Farben:** Blau = aktiv, Orange = ungesehene Aktionen, Rot (`!`) = destruktiver Befehl wartet auf Freigabe, Grau = pausiert.
- **Protokollfenster:**
  - Für jede aktive Konversation entsteht ein eigener Tab (`● Titel (Anzahl)`), in dem neue Befehle immer unten angehängt werden.
  - Über **„Tab als gesehen markieren“** oder **„Alle gesehen & schließen“** räumst du gesehene Einträge weg; das Fenster blendet sich dann wieder aus.
  - Über **„Copy with Prompt“** kopierst du den gesamten angezeigten Inhalt inklusive eines Prüf-Prompts für eine unabhängige KI-Sicherheitskontrolle in die Zwischenablage.
  - Im Tab **„Verlauf“** bleibt die gesamte Historie aus `%LOCALAPPDATA%\AdminGate\audit.jsonl` jederzeit abrufbar.
- **Schutz vor destruktiven Befehlen:**
  - Befehle wie `diskpart`, `format`, `bcdedit`, `reg delete HKLM\...` oder System-Neustarts werden nicht blind ausgeführt, sondern blenden im jeweiligen Tab eine rote Bestätigungsleiste (**Freigeben** / **Ablehnen**) ein.

## Installation (Autostart ohne UAC)

Einmalig erhöht ausführen:

```powershell
pwsh -NoProfile -File "L:\Dropbox\Prog\antigravity\AdminGate\scripts\Install-AdminGateTask.ps1"
```

## In Testing

- Erstinstallation & End-to-End-Test mit automatischer Admin-Ausführung, Tab-Anzeige und Audit-Log.
