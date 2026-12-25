"""Lightweight, lossless regex syntax highlighting for logged shell commands."""

from __future__ import annotations

import re
import tkinter as tk

_PWSH_RE = re.compile(
    r"(?P<syn_comment>#[^\n]*)"
    r'|(?P<syn_string>"(?:`.|[^"`])*"|\'(?:\'\'|[^\'])*\')'
    r"|(?P<syn_type>\[[A-Za-z_][A-Za-z0-9_.\[\], ]*\])"
    r"|(?P<syn_var>\$[A-Za-z_][A-Za-z0-9_:.]*|\$\{[^}]*\}|\$[?^])"
    r"|(?P<syn_op>(?<!\w)-(?:eq|ne|gt|ge|lt|le|like|notlike|match|notmatch|"
    r"contains|notcontains|in|notin|replace|split|join|and|or|xor|not|band|bor|is|isnot|as|f)\b)"
    r"|(?P<syn_param>(?<!\w)-[A-Za-z][A-Za-z0-9_-]*)"
    r"|(?P<syn_cmdlet>\b[A-Za-z]+-[A-Za-z][A-Za-z0-9]*\b)"
    r"|(?P<syn_num>\b(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?)\b)"
    r"|(?P<syn_punct>[|&;(){}=,<>!+*/]+)",
    re.IGNORECASE,
)

_CMD_RE = re.compile(
    r"(?P<syn_comment>^\s*(?:rem\b|::)[^\n]*)"
    r'|(?P<syn_string>"(?:""|[^"])*")'
    r"|(?P<syn_var>%[A-Za-z_][A-Za-z0-9_]*%)"
    r"|(?P<syn_param>(?<!\S)/[A-Za-z0-9?]+)"
    r"|(?P<syn_num>\b(?:0[xX][0-9a-fA-F]+|\d+)\b)"
    r"|(?P<syn_punct>&&|\|\||[|&;()=<>])",
    re.IGNORECASE | re.MULTILINE,
)

_SYNTAX_COLORS = {
    "syn_comment": "#6a9955",
    "syn_string": "#ce9178",
    "syn_type": "#4ec9b0",
    "syn_var": "#9cdcfe",
    "syn_op": "#c586c0",
    "syn_param": "#92caf4",
    "syn_cmdlet": "#dcdcaa",
    "syn_num": "#b5cea8",
    "syn_punct": "#d4d4d4",
}


def tokenize_command(shell: str, command: str) -> list[tuple[str, str]]:
    """Tokenize a shell command into lossless (text, tag_name) spans."""
    if not command:
        return []
    pattern = _CMD_RE if shell.lower().strip() == "cmd" else _PWSH_RE
    tokens: list[tuple[str, str]] = []
    pos = 0
    for match in pattern.finditer(command):
        if match.start() > pos:
            tokens.append((command[pos : match.start()], "cmd"))
        tag = match.lastgroup or "cmd"
        tokens.append((match.group(0), tag))
        pos = match.end()
    if pos < len(command):
        tokens.append((command[pos:], "cmd"))
    return tokens


def configure_syntax_tags(widget: tk.Text) -> None:
    """Register syntax highlighting tags on a Tkinter Text widget."""
    for tag, color in _SYNTAX_COLORS.items():
        widget.tag_configure(tag, foreground=color)
