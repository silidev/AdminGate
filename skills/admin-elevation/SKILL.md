---
name: admin-elevation
description: >-
  Runbook for Windows administrator elevation (default: AdminGate tray runner
  via scripts/Invoke-AdminGate.ps1 / cli.py with zero UAC prompts and full
  audit logging; fallback: gsudo in the same console or RunAs window). Load
  whenever a task truly needs admin rights.
---

# Admin Elevation (AdminGate Default + UAC Fallback)

- `IF` a command truly requires admin rights (never elevate non-admin steps) -> run via **AdminGate** first (no UAC prompt when running & active; full audit log including script contents + unseen-actions window).
- **Minimal audit scope:** Keep scripts/commands as short as possible for audit review; do NOT bundle separate admin steps into one script (multiple AdminGate calls require zero UAC prompts).
- **Fallback chain:** `IF` AdminGate exits `125` (`ADMINGATE_UNAVAILABLE`) or `126` (`ADMINGATE_PAUSED`) -> fall back to `gsudo` (or a visible elevated `Start-Process -Verb RunAs` window if interactive input is required). `IF` AdminGate exits `1223` (`ADMINGATE_DENIED` — destructive command rejected by user) -> respect rejection and do not retry via `gsudo`.

## Primary Default: AdminGate (`scripts/Invoke-AdminGate.ps1`)
- The wrapper lives two levels above this skill file (`<AdminGate>/scripts/Invoke-AdminGate.ps1`) and invokes `<AdminGate>/cli.py`.
- Inline command (`pwsh`):
  ```powershell
  pwsh -NoProfile -File "<AdminGate>\scripts\Invoke-AdminGate.ps1" -Command "<cmd>"
  ```
- Script file / Windows PowerShell / CMD: add `-File "<script.ps1>"`, `-UseWindowsPowerShell`, or `-Cmd`; optional `-WorkingDirectory "<path>"`, `-Title "<tab title>"`, `-TimeoutSeconds <int>`.
- `-File` executions log the **complete script content** (and run the destructive-command guard against the script body, not just the file path).
- Automatically tags the current `ANTIGRAVITY_CONVERSATION_ID` to its own tab in the AdminGate window and logs full command/script content + output to `%LOCALAPPDATA%\AdminGate\audit.jsonl`.

## Fallback 1 (Same Console UAC): `gsudo`
- Use when AdminGate is unavailable/paused (`125`/`126`) or when bootstrapping AdminGate itself.
- **Single UAC per turn:** `WHEN` multiple elevated steps are needed via `gsudo` in one turn -> bundle them into a single script/command (`gsudo pwsh -NoProfile -File "<script.ps1>"`).
- **Pre-start transparency:** `BEFORE` triggering a UAC prompt -> briefly tell the user in chat which admin command/script is about to run.
- **Respect UAC cancel:** `IF` the user cancels UAC (ExitCode `1223` / `UAC_CANCELLED`) -> respect it and do not retry unprompted.
- Call: `gsudo <cmd>` (if `gsudo.exe` is not in session `PATH`: `& "C:\Program Files\gsudo\Current\gsudo.exe" <cmd>`).
- PowerShell: `gsudo pwsh -NoProfile -Command "<cmd>"` or `gsudo pwsh -NoProfile -File "<script.ps1>"`.

## Fallback 2 (Visible Admin Window): `Start-Process -Verb RunAs`
- Use ONLY if `gsudo` fails or a separate visible interactive admin window is required:
  ```powershell
  Start-Process pwsh.exe -Verb RunAs -ArgumentList '-NoProfile', '-NoExit', '-Command', '<cmd>'
  ```
