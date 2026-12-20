"""Destructive command detection for AdminGate."""

from __future__ import annotations

import re

DEFAULT_DESTRUCTIVE_PATTERNS: tuple[str, ...] = (
    r"\bdiskpart\b",
    r"\bformat(?:\.com)?\s+[a-z]:",
    r"\bbcdedit\b",
    r"\breg(?:\.exe)?\s+delete\s+HKLM\\",
    r"\bcipher\s+/w\b",
    r"\bvssadmin\s+delete\s+shadows\b",
    r"\bwbadmin\s+delete\b",
    r"\bClear-Disk\b",
    r"\bFormat-Volume\b",
    r"\bRemove-Partition\b",
    r"\bStop-Computer\b|\bRestart-Computer\b|\bshutdown(?:\.exe)?\s+/[sr]\b",
)


def match_destructive(command: str, patterns: list[str] | tuple[str, ...]) -> str | None:
    """Return the first matching destructive regex pattern or None."""
    if not command:
        return None
    for pattern in patterns:
        try:
            if re.search(pattern, command, flags=re.IGNORECASE):
                return pattern
        except re.error:
            continue
    return None
