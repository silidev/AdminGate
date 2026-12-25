# AdminGate

## Motivation
Many Windows tasks briefly need administrator privileges. Instead of blindly clicking through UAC prompts without seeing the exact command—or losing track of what ran with elevated rights—**AdminGate** runs once with admin privileges in the system tray. Every command is logged in full, and unseen executions appear grouped by conversation in a single review window.

## Usage
- **System Tray:**
  - **Left-click:** Opens the log window in the foreground.
  - **Right-click:** Menu to open the window, toggle pause/active (`AdminGate aktiv`), open the audit log, open `config.json`, or exit.
  - **Icon colors:** Blue = active, Orange = unseen actions, Red (`!`) = destructive command awaiting approval, Gray = paused.
- **Log Window:**
  - Each active conversation gets its own tab, appending new commands at the bottom.
  - New unseen executions open the log window silently in the background (`HWND_BOTTOM`) without covering active work, while the taskbar button flashes and the tray icon turns orange (or red `!` for approvals).
  - ANSI colors and formatting in command output are rendered natively (other control escape sequences are stripped), and logged shell commands are syntax-highlighted for readability.
  - Use **Mark tab as seen** or **Mark all seen & close** to clear reviewed entries and hide the window again.
  - Use **Copy with Prompt** on individual tabs to copy that tab's log together with a security-review prompt for an independent AI check.
  - **AI Security Review Banner (`KI-Sicherheitsprüfung`):**
    - Shows how many commands have not been checked by an external AI yet, their combined size, and how long they have been accumulating.
    - Click **KI-Check kopieren** to copy all unreviewed commands with a security-review prompt to the clipboard and persistently mark them as checked (so the next copy only includes new commands).
    - Click **ⓘ** next to the button for a quick explanation and the timestamp of the last check.
  - The **History** tab keeps the full log from `%LOCALAPPDATA%\AdminGate\audit.jsonl` accessible at any time.
- **Audit Logging:**
  - Inline commands and `-File` scripts are logged with their **complete content** in `%LOCALAPPDATA%\AdminGate\audit.jsonl`, the log window, and **Copy with Prompt**.
  - The destructive-command guard also scans the body of `-File` scripts before execution.
- **Destructive Command Guard:**
  - Commands matching risky patterns (e.g., `diskpart`, `format`, `bcdedit`, `reg delete HKLM\...`, or system restarts) pause behind a confirmation bar (**Approve** / **Deny**) instead of executing immediately.

## Installation (Autostart without UAC)
Run once from an elevated PowerShell prompt:
```powershell
pwsh -NoProfile -File ".\scripts\Install-AdminGateTask.ps1"
```

## Antigravity Plugin / Skill
This repository also ships as an Antigravity plugin (`plugin.json`) with the bundled `admin-elevation` skill at `skills/admin-elevation/SKILL.md`.
Add `AdminGate` to your `plugins.json` `include_only` list to use the exact same skill directly from this repo with no duplicate copies.

## In Testing
- Persistent AI security review accumulator banner (`KI-Check kopieren` + `ⓘ` info button) that tracks unreviewed commands across sessions and marks copied entries as checked.

## Tested On
- Windows 10 Pro (64-bit)
- PowerShell 7 (`pwsh`)
- Python 3.11

## More Antigravity Tools
- Web catalog: [silidev.github.io/#antigravity](https://silidev.github.io/#antigravity)
- Curated index: [github.com/silidev/agyTools](https://github.com/silidev/agyTools)
