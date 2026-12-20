---
name: admin-elevation
description: >-
  Runbook for Windows administrator elevation (default: AdminGate tray runner
  via scripts/Invoke-AdminGate.ps1 / cli.py with zero UAC prompts and full
  audit logging; fallback: Start-Process -Verb RunAs). Load whenever a task
  truly needs admin rights.
---

# Admin Elevation (AdminGate Default + UAC Fallback)

- `IF` a command truly requires admin rights (never elevate non-admin steps) -> run via **AdminGate** first (no UAC prompt when running & active; full audit log including script contents + unseen-actions window).
- **Minimal audit scope:** Keep scripts/commands as short as possible for audit review; do NOT bundle separate admin steps into one script (multiple AdminGate calls require zero UAC prompts).
- **Fallback chain:** `IF` AdminGate exits `125` (`ADMINGATE_UNAVAILABLE`) or `126` (`ADMINGATE_PAUSED`) -> fall back to `Start-Process -Verb RunAs`. `IF` AdminGate exits `1223` (`ADMINGATE_DENIED` — destructive command rejected by user) -> respect rejection and do not retry via UAC.

## Primary Default: AdminGate (`scripts/Invoke-AdminGate.ps1`)
- The wrapper lives two levels above this skill file (`<AdminGate>/scripts/Invoke-AdminGate.ps1`) and invokes `<AdminGate>/cli.py`.
- Inline command (`pwsh`):
  ```powershell
  pwsh -NoProfile -File "<AdminGate>\scripts\Invoke-AdminGate.ps1" -Command "<cmd>"
  ```
- Script file / Windows PowerShell / CMD: add `-File "<script.ps1>"`, `-UseWindowsPowerShell`, or `-Cmd`; optional `-WorkingDirectory "<path>"`, `-Title "<tab title>"`, `-TimeoutSeconds <int>`.
- `-File` executions log the **complete script content** (and run the destructive-command guard against the script body, not just the file path).
- Automatically tags the current `ANTIGRAVITY_CONVERSATION_ID` to its own tab in the AdminGate window and logs full command/script content + output to `%LOCALAPPDATA%\AdminGate\audit.jsonl`.

## Fallback (Visible UAC Window): `Start-Process -Verb RunAs`
- Use when AdminGate is unavailable/paused (`125`/`126`), when bootstrapping AdminGate itself, or when a visible interactive admin window is required:
  - **Single UAC per turn:** `WHEN` multiple elevated steps are needed via UAC fallback in one turn -> bundle them into a single script/command.
  - **Pre-start transparency:** `BEFORE` triggering a UAC prompt -> briefly tell the user in chat which admin command/script is about to run.
  - **Respect UAC cancel:** `IF` the user cancels UAC (`1223` / `UAC_CANCELLED`) -> respect it and do not retry unprompted.
  ```powershell
  Start-Process pwsh.exe -Verb RunAs -ArgumentList '-NoProfile', '-NoExit', '-Command', '<cmd>'
  ```
