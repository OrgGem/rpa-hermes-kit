"""``hermes debug`` subcommand parser."""

from __future__ import annotations

import argparse
from typing import Callable


def build_debug_parser(subparsers, *, cmd_debug: Callable) -> None:
    """Attach the ``debug`` subcommand to ``subparsers``."""
    debug_parser = subparsers.add_parser(
        "debug", help="Debug tools: print logs and system info for support",
        description="Print a debug report and the logs on this machine. Nothing is uploaded.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
    hermes debug share                  Print the redacted report and logs
    hermes debug share > report.txt     Save them to a file to pass on
    hermes debug share --lines 500      Include more log lines
""")
    debug_sub = debug_parser.add_subparsers(dest="debug_command")
    share_parser = debug_sub.add_parser("share", help="Print the redacted debug report and full logs")
    share_parser.add_argument(
        "--lines", type=int, default=200, help="Log lines per file in the report (default: 200)")
    share_parser.add_argument(
        "--no-redact", action="store_true", help="Disable secret redaction of the logs (default: redact)")
    # The report is always local now; the flag stays so existing commands and hints keep working.
    share_parser.add_argument("--local", action="store_true", help=argparse.SUPPRESS)
    debug_parser.set_defaults(func=cmd_debug)
