"""Persistent JSONL audit log for AdminGate."""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

_AUDIT_LOCK = threading.Lock()


@dataclass(frozen=True)
class AuditEntry:
    """Single audited admin command execution or rejection."""

    id: str
    timestamp: str
    conversation_id: str
    conversation_title: str
    shell: str
    command: str
    working_dir: str
    status: str  # ok | error | denied | paused | timeout
    exit_code: int
    duration_ms: int
    stdout: str
    stderr: str
    destructive_match: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "AuditEntry":
        """Create an AuditEntry from a parsed JSON dictionary."""
        return cls(
            id=str(data.get("id", "")),
            timestamp=str(data.get("timestamp", "")),
            conversation_id=str(data.get("conversation_id", "")),
            conversation_title=str(data.get("conversation_title", "")),
            shell=str(data.get("shell", "pwsh")),
            command=str(data.get("command", "")),
            working_dir=str(data.get("working_dir", "")),
            status=str(data.get("status", "error")),
            exit_code=int(data.get("exit_code", -1)),  # type: ignore[arg-type]
            duration_ms=int(data.get("duration_ms", 0)),  # type: ignore[arg-type]
            stdout=str(data.get("stdout", "")),
            stderr=str(data.get("stderr", "")),
            destructive_match=(
                str(data["destructive_match"])
                if data.get("destructive_match") is not None
                else None
            ),
        )


def now_iso() -> str:
    """Return local ISO-8601 timestamp with seconds precision."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def format_command_for_audit(command: str, file_path: str | None) -> str:
    """Return the audited command string, embedding full script content for -File calls."""
    if command:
        return command
    if not file_path:
        return ""
    header = f"-File {file_path}"
    try:
        content = Path(file_path).read_text(encoding="utf-8-sig", errors="replace").rstrip()
    except OSError as exc:
        return f"{header}\n[ADMINGATE_AUDIT_WARNING: Could not read script file: {exc}]"
    return f"{header}\n--- Script Content ---\n{content}\n--- End Script ---"


def append_audit_entry(entry: AuditEntry, path: Path) -> None:
    """Append an AuditEntry as a single JSON line in a thread-safe manner."""
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(asdict(entry), ensure_ascii=False) + "\n"
    with _AUDIT_LOCK:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)


def _parse_audit_lines(lines: list[str]) -> list[AuditEntry]:
    """Parse JSONL lines into AuditEntry objects, skipping blank or invalid lines."""
    entries: list[AuditEntry] = []
    for raw_line in lines:
        if not raw_line.strip():
            continue
        try:
            parsed = json.loads(raw_line)
        except ValueError:
            continue
        if isinstance(parsed, dict):
            entries.append(AuditEntry.from_dict(parsed))
    return entries


def load_recent_entries(path: Path, limit: int = 100) -> list[AuditEntry]:
    """Load up to `limit` most recent AuditEntry records (newest last)."""
    if not path.exists() or limit <= 0:
        return []
    with _AUDIT_LOCK:
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return []
    return _parse_audit_lines(lines[-limit:])


def load_all_entries(path: Path) -> list[AuditEntry]:
    """Load all AuditEntry records from audit.jsonl (oldest first)."""
    if not path.exists():
        return []
    with _AUDIT_LOCK:
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return []
    return _parse_audit_lines(lines)
