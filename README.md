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
  - Use **Mark tab as seen** or **Mark all seen & close** to clear reviewed entries and hide the window again.
  - Use **Copy with Prompt** to copy the displayed log together with a security-review prompt for an independent AI check.
  - The **History** tab keeps the full log from `%LOCALAPPDATA%\AdminGate\audit.jsonl` accessible at any time.
- **Destructive Command Guard:**
  - Commands matching risky patterns (e.g., `diskpart`, `format`, `bcdedit`, `reg delete HKLM\...`, or system restarts) pause behind a confirmation bar (**Approve** / **Deny**) instead of executing immediately.

## Installation (Autostart without UAC)
Run once from an elevated PowerShell prompt:
```powershell
pwsh -NoProfile -File ".\scripts\Install-AdminGateTask.ps1"
```

## Tested On
- Windows 10 Pro (64-bit)
- PowerShell 7 (`pwsh`)
- Python 3.11

## More Antigravity Tools
- Web catalog: [silidev.github.io/#antigravity](https://silidev.github.io/#antigravity)
- Curated index: [github.com/silidev/agyTools](https://github.com/silidev/agyTools)
