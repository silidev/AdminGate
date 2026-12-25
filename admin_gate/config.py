"""Configuration and server state persistence for AdminGate."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .guard import DEFAULT_DESTRUCTIVE_PATTERNS

_DATA_DIR_NAME = "AdminGate"


@dataclass(frozen=True)
class AdminGateConfig:
    """Persistent user configuration for AdminGate."""

    enabled: bool = True
    confirm_destructive: bool = True
    destructive_patterns: list[str] = field(
        default_factory=lambda: list(DEFAULT_DESTRUCTIVE_PATTERNS)
    )
    command_timeout_seconds: int = 600
    max_output_bytes: int = 262144
    show_window_without_focus: bool = True


@dataclass(frozen=True)
class ServerInfo:
    """Runtime connection info for the active AdminGate IPC server."""

    port: int
    pid: int
    token: str


def get_data_dir() -> Path:
    """Return the local AppData directory for AdminGate."""
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    path = base / _DATA_DIR_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_config_path(data_dir: Path | None = None) -> Path:
    """Return the path to config.json."""
    return (data_dir or get_data_dir()) / "config.json"


def get_server_path(data_dir: Path | None = None) -> Path:
    """Return the path to server.json."""
    return (data_dir or get_data_dir()) / "server.json"


def get_audit_path(data_dir: Path | None = None) -> Path:
    """Return the path to audit.jsonl."""
    return (data_dir or get_data_dir()) / "audit.jsonl"


def get_review_state_path(data_dir: Path | None = None) -> Path:
    """Return the path to review_state.json."""
    return (data_dir or get_data_dir()) / "review_state.json"


def ensure_config_file(path: Path | None = None) -> Path:
    """Create config.json with defaults if missing and return its path."""
    target = path or get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        save_config(AdminGateConfig(), target)
    return target


def load_config(path: Path | None = None) -> AdminGateConfig:
    """Load AdminGateConfig from disk, falling back to defaults on invalid fields."""
    target = path or get_config_path()
    if not target.exists():
        return AdminGateConfig()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return AdminGateConfig()
    if not isinstance(raw, dict):
        return AdminGateConfig()

    patterns = raw.get("destructive_patterns")
    if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
        patterns = list(DEFAULT_DESTRUCTIVE_PATTERNS)

    return AdminGateConfig(
        enabled=bool(raw.get("enabled", True)),
        confirm_destructive=bool(raw.get("confirm_destructive", True)),
        destructive_patterns=patterns,
        command_timeout_seconds=max(5, int(raw.get("command_timeout_seconds", 600))),
        max_output_bytes=max(4096, int(raw.get("max_output_bytes", 262144))),
        show_window_without_focus=bool(raw.get("show_window_without_focus", True)),
    )


def save_config(config: AdminGateConfig, path: Path | None = None) -> None:
    """Write AdminGateConfig to disk atomically."""
    target = path or get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(config), indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(target)


def write_server_info(port: int, pid: int, token: str, path: Path | None = None) -> Path:
    """Write runtime server.json for local CLI clients."""
    target = path or get_server_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"port": int(port), "pid": int(pid), "token": token}
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(target)
    return target


def read_server_info(path: Path | None = None) -> ServerInfo | None:
    """Read server.json if present and valid; otherwise return None."""
    target = path or get_server_path()
    if not target.exists():
        return None
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    port = raw.get("port")
    pid = raw.get("pid")
    token = raw.get("token")
    if isinstance(port, int) and isinstance(pid, int) and isinstance(token, str) and token:
        return ServerInfo(port=port, pid=pid, token=token)
    return None


def remove_server_info(path: Path | None = None) -> None:
    """Remove server.json on shutdown."""
    target = path or get_server_path()
    try:
        target.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass
