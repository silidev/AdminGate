"""Elevated subprocess command execution for AdminGate."""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExecutionResult:
    """Outcome of a subprocess command execution."""

    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False


def _truncate_text(text: str, max_bytes: int) -> str:
    encoded = text.encode("utf-8", errors="replace")
    if len(encoded) <= max_bytes:
        return text
    clipped = encoded[:max_bytes].decode("utf-8", errors="ignore")
    return f"{clipped}\n... [truncated to {max_bytes} bytes]"


def _build_argv(shell: str, command: str, file_path: str | None) -> list[str]:
    norm = shell.lower().strip()
    if norm == "cmd":
        if file_path:
            return ["cmd.exe", "/c", file_path]
        return ["cmd.exe", "/c", command]
    exe = "powershell.exe" if norm == "powershell" else "pwsh.exe"
    if file_path:
        return [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", file_path]
    return [exe, "-NoProfile", "-NonInteractive", "-Command", command]


def execute_command(
    shell: str,
    command: str,
    file_path: str | None,
    working_dir: str | None,
    timeout_seconds: int,
    max_output_bytes: int,
) -> ExecutionResult:
    """Execute a shell command or script file without creating a console window."""
    argv = _build_argv(shell, command, file_path)
    cwd = working_dir if working_dir and Path(working_dir).is_dir() else None
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    started = time.monotonic()

    try:
        proc = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            creationflags=creationflags,
        )
        duration_ms = int((time.monotonic() - started) * 1000)
        return ExecutionResult(
            exit_code=int(proc.returncode),
            stdout=_truncate_text(proc.stdout or "", max_output_bytes),
            stderr=_truncate_text(proc.stderr or "", max_output_bytes),
            duration_ms=duration_ms,
            timed_out=False,
        )
    except subprocess.TimeoutExpired as exc:
        duration_ms = int((time.monotonic() - started) * 1000)
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        timeout_msg = f"ADMINGATE_TIMEOUT: Command exceeded {timeout_seconds}s limit."
        combined_err = f"{err}\n{timeout_msg}".strip() if err else timeout_msg
        return ExecutionResult(
            exit_code=124,
            stdout=_truncate_text(out, max_output_bytes),
            stderr=_truncate_text(combined_err, max_output_bytes),
            duration_ms=duration_ms,
            timed_out=True,
        )
    except OSError as exc:
        duration_ms = int((time.monotonic() - started) * 1000)
        return ExecutionResult(
            exit_code=127,
            stdout="",
            stderr=f"ADMINGATE_EXEC_ERROR: {exc}",
            duration_ms=duration_ms,
            timed_out=False,
        )
