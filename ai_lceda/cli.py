"""Command-line entry point for early project diagnostics."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence

from . import __version__
from .doctor import collect_environment


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-lceda",
        description="AI-LCEDA autonomous hardware development agent",
    )
    parser.add_argument("--version", action="version", version=__version__)

    subparsers = parser.add_subparsers(dest="command")
    doctor = subparsers.add_parser(
        "doctor",
        help="check the local Python, Git, JLCEDA CLI, and DeepSeek configuration",
    )
    doctor.add_argument(
        "--json",
        action="store_true",
        help="print the complete diagnostic report as JSON",
    )
    return parser


def format_doctor(report: dict[str, object]) -> str:
    environment = report["environment"]
    checks = report["checks"]
    lines = [
        f"AI-LCEDA environment doctor ({report['status']})",
        f"Python: {environment['python_version']}",
        f"Git: {checks['git']['value'] if checks['git']['available'] else 'not found'}",
        "JLCEDA CLI: "
        + (
            checks["jlceda_cli"]["path"]
            if checks["jlceda_cli"]["configured"]
            else "not configured (set LCEDA_CLI_PATH)"
        ),
        "DeepSeek API key: "
        + ("configured" if checks["deepseek_api_key"]["configured"] else "not configured"),
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        report = collect_environment()
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_doctor(report))
        return 0 if report["status"] == "ready" else 2

    parser.print_help()
    return 0

