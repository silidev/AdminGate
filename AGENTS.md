# AGENTS.md — AdminGate (`AGA`)

- **Project code:** `AGA`
- **Git layout:** Split repo (`D:/helge/git-repos/AdminGate.git` via `.git` pointer on `L:`).
- **Runtime data:** `%LOCALAPPDATA%\AdminGate\` (`config.json`, `server.json`, `audit.jsonl`, `review_state.json`).

## Architecture

Dependency-free Python 3.11+ elevated Windows system tray application (`ctypes` + `tkinter` + `socketserver`):

- `admin_gate/config.py`: Persists `AdminGateConfig` (`enabled`, `confirm_destructive`, `destructive_patterns`, `command_timeout_seconds`, `max_output_bytes`, `show_window_without_focus`) in `config.json` and `ServerInfo` (`port`, `pid`, `token`) in `server.json`.
- `admin_gate/guard.py`: Case-insensitive regex matcher (`match_destructive`) for destructive OS commands (`diskpart`, `format X:`, `bcdedit`, `reg delete HKLM\...`, `cipher /w`, `vssadmin delete shadows`, `wbadmin delete`, `Clear-Disk`, `Format-Volume`, `Remove-Partition`, `Stop-Computer`/`Restart-Computer`/`shutdown /s|/r`).
- `plugin.json` & `skills/admin-elevation/SKILL.md`: Antigravity plugin manifest and bundled `admin-elevation` skill (single source of truth; loaded via `plugins.json` `include_only`).
- `admin_gate/audit.py`: Thread-safe JSONL append (`append_audit_entry`), full script content embedding (`format_command_for_audit`), and history reader (`load_recent_entries`) for `audit.jsonl`.
- `admin_gate/executor.py`: Subprocess runner (`pwsh`, `powershell`, `cmd`) with `CREATE_NO_WINDOW`, timeout handling, and UTF-8 output truncation.
- `admin_gate/ipc.py`: `AdminGateServer` bound to `127.0.0.1:0`, authenticated via 256-bit hex token (`hmac.compare_digest`). Returns exit code `126` (`ADMINGATE_PAUSED`) when paused, `1223` (`ADMINGATE_DENIED`) when destructive confirmation is rejected/timed out, and `125` (`ADMINGATE_UNAVAILABLE`) on client connection failure.
- `admin_gate/client.py` & `cli.py`: Local client resolving conversation title via `ConversationService/GetConversation` (`ANTIGRAVITY_CONVERSATION_ID` / `ANTIGRAVITY_LS_ADDRESS` / `ANTIGRAVITY_CSRF_TOKEN`) and sending newline-delimited JSON requests.
- `admin_gate/win32_api.py`, `admin_gate/icons.py`, `admin_gate/tray.py`: Dedicated Win32 tray thread (`Shell_NotifyIconW` with `NIF_GUID`, `TaskbarCreated` recovery, `NotifyIconSettings\IsPromoted`), 4 icon states (`active`, `unread`, `confirm`, `paused`), and non-focus-stealing window reveal (`SW_SHOWNA` + `FlashWindowEx`).
- `admin_gate/ansi.py`: Dependency-free ANSI SGR parser (`parse_ansi`, `strip_ansi`) rendering SGR colors/styles as `tk.Text` tags and stripping non-SGR control escapes.
- `admin_gate/highlight.py`: Lossless single-pass regex command highlighter (`tokenize_command`) for `pwsh`/`powershell` and `cmd`.
- `admin_gate/ui.py`, `admin_gate/review_bar.py`, `admin_gate/review_state.py`, & `admin_gate/review_prompt.py`: Single `tkinter`/`ttk.Notebook` window with persistent `ReviewBanner` (`KI-Check kopieren` + `ⓘ` info button + `review_state.json` watermark), per-conversation unseen tabs, bottom-appended entries, ANSI-rendered output, syntax-highlighted commands, destructive command confirmation bar (`Freigeben` / `Ablehnen`), `Copy with Prompt` clipboard audit export, and `Verlauf` tab.
- `scripts/Invoke-AdminGate.ps1`: PowerShell wrapper for `cli.py`.
- `scripts/Install-AdminGateTask.ps1`: Registers `AdminGate-Tray` Scheduled Task (`AtLogOn`, `RunLevel Highest`) and Start Menu shortcut `AdminGate (AGA).lnk`.

## Restarting the Tray Process

WHEN restarting `AdminGate` after code changes -> run `scripts/Restart-AdminGate.ps1` (if running inside AdminGate itself, launch it detached with `-DelayMs 400` so the IPC reply finishes before `pythonw.exe` exits; if AdminGate is stopped, run it from an elevated PowerShell via `Start-Process pwsh.exe -Verb RunAs`):

```powershell
pwsh -NoProfile -File "L:\Dropbox\Prog\antigravity\AdminGate\scripts\Restart-AdminGate.ps1"
```

AFTER restarting AdminGate -> verify BOTH `server.json` PID AND actual tray icon visibility in Explorer (e.g. via `TrayIconsMenu` `tray_reader`); never assume `server.json` alone means the tray icon registered (force-killing leaves stale `NIF_GUID` entries).

## Testing

```powershell
python -m unittest discover -s "L:\Dropbox\Prog\antigravity\AdminGate\tests" -v
```
