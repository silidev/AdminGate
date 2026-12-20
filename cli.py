"""CLI client entrypoint for executing commands via AdminGate."""

from __future__ import annotations

import argparse
import sys

from admin_gate.client import run_remote_command


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(description="Execute an elevated command via AdminGate.")
    parser.add_argument("--command", default="", help="Inline command to run.")
    parser.add_argument("--file", dest="file_path", default=None, help="Script file to run.")
    parser.add_argument(
        "--shell",
        choices=("pwsh", "powershell", "cmd"),
        default="pwsh",
        help="Target shell (default: pwsh).",
    )
    parser.add_argument("--cwd", dest="working_dir", default=None, help="Working directory.")
    parser.add_argument("--conversation-id", default=None, help="Override conversation ID.")
    parser.add_argument("--title", default=None, help="Override conversation/tab title.")
    parser.add_argument("--timeout", type=int, default=600, help="Command timeout in seconds.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run CLI request, print stdout/stderr, and return remote exit code."""
    args = build_parser().parse_args(argv)
    if not args.command and not args.file_path:
        sys.stderr.write("AdminGate CLI error: either --command or --file is required.\n")
        return 2

    resp = run_remote_command(
        command=args.command,
        file_path=args.file_path,
        shell=args.shell,
        working_dir=args.working_dir,
        conversation_id=args.conversation_id,
        conversation_title=args.title,
        timeout_seconds=args.timeout,
    )
    stdout = str(resp.get("stdout") or "")
    stderr = str(resp.get("stderr") or "")
    if stdout:
        sys.stdout.write(stdout)
        if not stdout.endswith("\n"):
            sys.stdout.write("\n")
    if stderr:
        sys.stderr.write(stderr)
        if not stderr.endswith("\n"):
            sys.stderr.write("\n")
    return int(resp.get("exitCode", 1))


if __name__ == "__main__":
    sys.exit(main())
