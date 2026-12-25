"""Minimal, dependency-free ANSI SGR parser for Tkinter Text widgets."""

from __future__ import annotations

import re
import tkinter as tk
from dataclasses import dataclass

_ESCAPE_RE = re.compile(
    r"\x1b(?:\[(?P<csi>[0-?]*[ -/]*)(?P<cmd>[@-~])|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])"
)
_DEFAULT_FG = "#d4d4d4"
_DEFAULT_BG = "#1e1e1e"
_BASE_16 = (
    "#1e1e1e", "#cd3131", "#0dbc79", "#e5e510", "#2472c8", "#bc3fbc", "#11a8cd", "#d4d4d4",
    "#666666", "#f14c4c", "#23d18b", "#f5f543", "#3b8eea", "#d670d6", "#29b8db", "#ffffff",
)
_CUBE = (0, 95, 135, 175, 215, 255)
_ATTR = {1: ("bold", True), 2: ("dim", True), 3: ("italic", True), 4: ("underline", True),
         7: ("reverse", True), 23: ("italic", False), 24: ("underline", False), 27: ("reverse", False)}


def _ansi256_to_hex(index: int) -> str:
    idx = max(0, min(255, index))
    if idx < 16:
        return _BASE_16[idx]
    if idx < 232:
        n = idx - 16
        return f"#{_CUBE[n // 36]:02x}{_CUBE[(n % 36) // 6]:02x}{_CUBE[n % 6]:02x}"
    lv = 8 + (idx - 232) * 10
    return f"#{lv:02x}{lv:02x}{lv:02x}"


@dataclass
class _SgrState:
    fg: str | None = None
    bg: str | None = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False
    reverse: bool = False

    def reset(self) -> None:
        self.fg = self.bg = None
        self.bold = self.dim = self.italic = self.underline = self.reverse = False

    def to_tags(self) -> tuple[str, ...]:
        tags: list[str] = []
        fg, bg = (self.bg or _DEFAULT_BG, self.fg or _DEFAULT_FG) if self.reverse else (self.fg, self.bg)
        if fg:
            tags.append(f"ansi_fg_{fg}")
        elif self.dim:
            tags.append("ansi_dim")
        if bg:
            tags.append(f"ansi_bg_{bg}")
        if self.bold and self.italic:
            tags.append("ansi_bi")
        elif self.bold:
            tags.append("ansi_bold")
        elif self.italic:
            tags.append("ansi_italic")
        if self.underline:
            tags.append("ansi_underline")
        return tuple(tags)


def _apply_sgr(state: _SgrState, params: str) -> None:
    if not params:
        state.reset()
        return
    parts = [int(p) if p.isdigit() else 0 for p in params.split(";")]
    i = 0
    while i < len(parts):
        code = parts[i]
        if code == 0:
            state.reset()
        elif code in _ATTR:
            setattr(state, *_ATTR[code])
        elif code == 22:
            state.bold = state.dim = False
        elif 30 <= code <= 37 or 90 <= code <= 97:
            state.fg = _BASE_16[code - (30 if code < 40 else 82)]
        elif code == 39:
            state.fg = None
        elif 40 <= code <= 47 or 100 <= code <= 107:
            state.bg = _BASE_16[code - (40 if code < 50 else 92)]
        elif code == 49:
            state.bg = None
        elif code in (38, 48) and i + 1 < len(parts):
            mode = parts[i + 1]
            color: str | None = None
            if mode == 5 and i + 2 < len(parts):
                color = _ansi256_to_hex(parts[i + 2])
                i += 2
            elif mode == 2 and i + 4 < len(parts):
                r, g, b = (max(0, min(255, v)) for v in parts[i + 2 : i + 5])
                color = f"#{r:02x}{g:02x}{b:02x}"
                i += 4
            if color:
                setattr(state, "fg" if code == 38 else "bg", color)
        i += 1


def parse_ansi(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """Split text into (chunk, tag_names) pairs, rendering SGR and stripping other escapes."""
    clean = text.replace("\r\n", "\n").replace("\r", "")
    state = _SgrState()
    result: list[tuple[str, tuple[str, ...]]] = []
    pos = 0
    for match in _ESCAPE_RE.finditer(clean):
        if match.start() > pos:
            result.append((clean[pos : match.start()], state.to_tags()))
        if match.group("cmd") == "m":
            csi = match.group("csi") or ""
            if not csi or all(ch.isdigit() or ch == ";" for ch in csi):
                _apply_sgr(state, csi)
        pos = match.end()
    if pos < len(clean):
        result.append((clean[pos:], state.to_tags()))
    return result


def strip_ansi(text: str) -> str:
    """Remove all ANSI escape sequences from text."""
    return "".join(chunk for chunk, _ in parse_ansi(text))


def configure_ansi_tags(widget: tk.Text, font_family: str = "Consolas", font_size: int = 9) -> None:
    """Configure base ANSI style tags on a Tkinter Text widget."""
    widget.tag_configure("ansi_bold", font=(font_family, font_size, "bold"))
    widget.tag_configure("ansi_italic", font=(font_family, font_size, "italic"))
    widget.tag_configure("ansi_bi", font=(font_family, font_size, "bold italic"))
    widget.tag_configure("ansi_underline", underline=True)
    widget.tag_configure("ansi_dim", foreground="#808080")


def ensure_ansi_tag(widget: tk.Text, tag: str) -> str:
    """Lazily configure dynamic ANSI foreground/background color tags."""
    if tag.startswith("ansi_fg_#"):
        widget.tag_configure(tag, foreground=tag[len("ansi_fg_") :])
    elif tag.startswith("ansi_bg_#"):
        widget.tag_configure(tag, background=tag[len("ansi_bg_") :])
    return tag
