"""CLI client for sending elevated command requests to AdminGate."""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import read_server_info


def resolve_conversation_title(conversation_id: str | None) -> str:
    """Best-effort lookup of the Antigravity conversation title via ConversationService."""
    if not conversation_id:
        return "Manuell / Extern"

    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if ls_addr and csrf:
        url = f"http://{ls_addr}/product.v1.ConversationService/GetConversation"
        body = json.dumps({"conversationId": conversation_id}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Connect-Protocol-Version": "1",
                "x-antigravity-csrf-token": csrf,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                if isinstance(data, dict):
                    annotations = data.get("annotations") or {}
                    state = data.get("state") or {}
                    title = str(annotations.get("title") or state.get("summary") or "").strip()
                    if title:
                        return title
        except (OSError, ValueError, urllib.error.URLError):
            pass

    return f"Konversation {conversation_id[:8]}"


def run_remote_command(
    command: str = "",
    file_path: str | None = None,
    shell: str = "pwsh",
    working_dir: str | None = None,
    conversation_id: str | None = None,
    conversation_title: str | None = None,
    timeout_seconds: int = 600,
    server_path: Path | None = None,
) -> dict[str, Any]:
    """Send an execution request to the local AdminGate server and return its JSON response."""
    info = read_server_info(server_path)
    if info is None:
        return {
            "ok": False,
            "status": "unavailable",
            "exitCode": 125,
            "stdout": "",
            "stderr": "ADMINGATE_UNAVAILABLE: AdminGate tray app is not running (server.json missing).",
        }

    conv_id = conversation_id or os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or "manual"
    conv_title = conversation_title or resolve_conversation_title(
        None if conv_id == "manual" else conv_id
    )
    cwd = working_dir or os.getcwd()
    payload = {
        "action": "execute",
        "token": info.token,
        "shell": shell,
        "command": command,
        "file_path": file_path,
        "working_dir": cwd,
        "conversation_id": conv_id,
        "conversation_title": conv_title,
        "timeout_seconds": timeout_seconds,
    }
    raw_req = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")

    try:
        with socket.create_connection(("127.0.0.1", info.port), timeout=float(timeout_seconds) + 130.0) as sock:
            sock.sendall(raw_req)
            buf = bytearray()
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                buf.extend(chunk)
                if b"\n" in chunk:
                    break
    except OSError as exc:
        return {
            "ok": False,
            "status": "unavailable",
            "exitCode": 125,
            "stdout": "",
            "stderr": f"ADMINGATE_UNAVAILABLE: Could not connect to AdminGate ({exc}).",
        }

    line = buf.split(b"\n", 1)[0].decode("utf-8", errors="replace").strip()
    if not line:
        return {
            "ok": False,
            "status": "error",
            "exitCode": 125,
            "stdout": "",
            "stderr": "ADMINGATE_ERROR: Empty response from AdminGate server.",
        }
    try:
        parsed = json.loads(line)
        return parsed if isinstance(parsed, dict) else {"ok": False, "exitCode": 125, "stderr": "Invalid response"}
    except ValueError as exc:
        return {
            "ok": False,
            "status": "error",
            "exitCode": 125,
            "stdout": "",
            "stderr": f"ADMINGATE_ERROR: Invalid JSON response ({exc}).",
        }
