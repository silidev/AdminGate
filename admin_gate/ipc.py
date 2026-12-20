"""Localhost authenticated TCP IPC server for AdminGate."""

from __future__ import annotations

import hmac
import json
import os
import secrets
import socketserver
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .audit import AuditEntry, append_audit_entry, format_command_for_audit, now_iso
from .config import AdminGateConfig
from .executor import execute_command
from .guard import match_destructive

ConfirmCallback = Callable[["ConfirmRequest"], bool]
EventCallback = Callable[[str, dict[str, Any]], None]


@dataclass(frozen=True)
class ConfirmRequest:
    """Payload passed to the UI when a destructive command requires approval."""

    request_id: str
    conversation_id: str
    conversation_title: str
    shell: str
    command: str
    working_dir: str
    matched_pattern: str


class _ReusableThreadingTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class AdminGateServer:
    """Authenticated 127.0.0.1 JSON-line IPC server for elevated command execution."""

    def __init__(
        self,
        get_config: Callable[[], AdminGateConfig],
        audit_path: Path,
        confirm_callback: ConfirmCallback | None = None,
        event_callback: EventCallback | None = None,
        token: str | None = None,
        host: str = "127.0.0.1",
        port: int = 0,
    ) -> None:
        self._get_config = get_config
        self._audit_path = audit_path
        self._confirm_callback = confirm_callback
        self._event_callback = event_callback
        self.token = token or secrets.token_hex(32)
        self._server = _ReusableThreadingTCPServer((host, port), self._make_handler())
        self._server.timeout = 0.5
        self.port = int(self._server.server_address[1])
        self._thread: threading.Thread | None = None

    def _emit(self, kind: str, payload: dict[str, Any]) -> None:
        if self._event_callback is not None:
            try:
                self._event_callback(kind, payload)
            except Exception:
                pass

    def _make_handler(self) -> type[socketserver.StreamRequestHandler]:
        gate = self

        class _Handler(socketserver.StreamRequestHandler):
            def handle(self) -> None:
                raw = self.rfile.readline(1024 * 1024)
                if not raw:
                    return
                try:
                    req = json.loads(raw.decode("utf-8", errors="replace"))
                except ValueError:
                    resp: dict[str, Any] = {"ok": False, "exitCode": 400, "stderr": "Invalid JSON"}
                    self._send(resp)
                    return

                if not isinstance(req, dict):
                    self._send({"ok": False, "exitCode": 400, "stderr": "Invalid request"})
                    return

                resp = gate.handle_request(req)
                self._send(resp)

            def _send(self, payload: dict[str, Any]) -> None:
                data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
                self.wfile.write(data)
                self.wfile.flush()

        return _Handler

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any]:
        """Validate token and dispatch a ping or execute request."""
        provided = str(req.get("token", ""))
        if not hmac.compare_digest(provided, self.token):
            return {"ok": False, "status": "unauthorized", "exitCode": 401, "stderr": "ADMINGATE_UNAUTHORIZED"}

        action = str(req.get("action", "execute"))
        cfg = self._get_config()
        if action == "ping":
            return {"ok": True, "enabled": cfg.enabled, "pid": os.getpid()}
        if action != "execute":
            return {"ok": False, "status": "bad_request", "exitCode": 400, "stderr": f"Unknown action: {action}"}

        return self._handle_execute(req, cfg)

    def _handle_execute(self, req: dict[str, Any], cfg: AdminGateConfig) -> dict[str, Any]:
        entry_id = uuid.uuid4().hex[:12]
        conv_id = str(req.get("conversation_id") or "manual")
        conv_title = str(req.get("conversation_title") or "Manuell / Extern")
        shell = str(req.get("shell") or "pwsh")
        command = str(req.get("command") or "")
        file_path = str(req["file_path"]) if req.get("file_path") else None
        working_dir = str(req.get("working_dir") or "")
        timeout = min(cfg.command_timeout_seconds, max(5, int(req.get("timeout_seconds") or cfg.command_timeout_seconds)))
        display_cmd = format_command_for_audit(command, file_path)

        if not cfg.enabled:
            msg = "ADMINGATE_PAUSED: AdminGate is currently paused in the system tray."
            entry = AuditEntry(
                id=entry_id, timestamp=now_iso(), conversation_id=conv_id,
                conversation_title=conv_title, shell=shell, command=display_cmd,
                working_dir=working_dir, status="paused", exit_code=126,
                duration_ms=0, stdout="", stderr=msg,
            )
            append_audit_entry(entry, self._audit_path)
            self._emit("entry", {"entry": entry})
            return {"ok": False, "status": "paused", "exitCode": 126, "stdout": "", "stderr": msg}

        matched = match_destructive(display_cmd, cfg.destructive_patterns) if cfg.confirm_destructive else None
        if matched is not None:
            approved = False
            if self._confirm_callback is not None:
                approved = self._confirm_callback(
                    ConfirmRequest(
                        request_id=entry_id, conversation_id=conv_id,
                        conversation_title=conv_title, shell=shell,
                        command=display_cmd, working_dir=working_dir,
                        matched_pattern=matched,
                    )
                )
            if not approved:
                msg = f"ADMINGATE_DENIED: Destructive command rejected by user (matched: {matched})."
                entry = AuditEntry(
                    id=entry_id, timestamp=now_iso(), conversation_id=conv_id,
                    conversation_title=conv_title, shell=shell, command=display_cmd,
                    working_dir=working_dir, status="denied", exit_code=1223,
                    duration_ms=0, stdout="", stderr=msg, destructive_match=matched,
                )
                append_audit_entry(entry, self._audit_path)
                self._emit("entry", {"entry": entry})
                return {"ok": False, "status": "denied", "exitCode": 1223, "stdout": "", "stderr": msg}

        result = execute_command(
            shell=shell, command=command, file_path=file_path,
            working_dir=working_dir, timeout_seconds=timeout,
            max_output_bytes=cfg.max_output_bytes,
        )
        status = "timeout" if result.timed_out else ("ok" if result.exit_code == 0 else "error")
        entry = AuditEntry(
            id=entry_id, timestamp=now_iso(), conversation_id=conv_id,
            conversation_title=conv_title, shell=shell, command=display_cmd,
            working_dir=working_dir, status=status, exit_code=result.exit_code,
            duration_ms=result.duration_ms, stdout=result.stdout,
            stderr=result.stderr, destructive_match=matched,
        )
        append_audit_entry(entry, self._audit_path)
        self._emit("entry", {"entry": entry})
        return {
            "ok": result.exit_code == 0,
            "status": status,
            "exitCode": result.exit_code,
            "durationMs": result.duration_ms,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

    def start(self) -> None:
        """Start the IPC server in a background daemon thread."""
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._server.serve_forever, name="AdminGateIPC", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Shut down the IPC server cleanly."""
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
