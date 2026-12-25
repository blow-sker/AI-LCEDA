"""Command-line entry point for early project diagnostics."""

from __future__ import annotations

import argparse
import json
import sys
import threading
import webbrowser
from collections.abc import Sequence

from . import __version__
from .config import load_dotenv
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

    start = subparsers.add_parser(
        "start",
        help="start the local AI-LCEDA web workbench",
    )
    start.add_argument("--host", default="127.0.0.1", help="bind address")
    start.add_argument("--port", type=int, default=8765, help="local HTTP port")
    start.add_argument(
        "--no-browser",
        action="store_true",
        help="do not open the workbench in the default browser",
    )

    plan = subparsers.add_parser(
        "plan",
        help="use DeepSeek to produce spec.json and build-plan.json for a local project",
    )
    plan.add_argument("project_id", help="local project ID")

    review = subparsers.add_parser(
        "review",
        help="electrically review and repair a generated spec and build plan",
    )
    review.add_argument("project_id", help="local project ID")

    apply_block = subparsers.add_parser(
        "apply-block",
        help="replace a project plan with a versioned verified reference block",
    )
    apply_block.add_argument("project_id", help="local project ID")
    apply_block.add_argument("block_name", help="reference block name")

    eda = subparsers.add_parser(
        "eda-doctor",
        help="probe the installed JLCEDA Pro CLI and editor bridge",
    )
    eda.add_argument("--json", action="store_true", help="print JSON output")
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
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        report = collect_environment()
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_doctor(report))
        return 0 if report["status"] == "ready" else 2

    if args.command == "start":
        from .server import create_server

        server = create_server(host=args.host, port=args.port)
        actual_host, actual_port = server.server_address
        url = f"http://{actual_host}:{actual_port}/"
        print(f"AI-LCEDA workbench: {url}")
        print("Press Ctrl+C to stop the local service.")
        if not args.no_browser:
            threading.Timer(0.6, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping AI-LCEDA workbench.")
        finally:
            server.server_close()
        return 0

    if args.command == "plan":
        from .integrations.deepseek import DeepSeekClient, DeepSeekError
        from .orchestrator import ProjectOrchestrator
        from .planner import HardwarePlanner
        from .schemas import SchemaError
        from .store import ProjectStore
        from .config import workspace_root

        store = ProjectStore(workspace_root())
        orchestrator = ProjectOrchestrator(
            store,
            HardwarePlanner(DeepSeekClient()),
        )
        try:
            result = orchestrator.plan_project(args.project_id)
        except (DeepSeekError, SchemaError, KeyError, ValueError) as exc:
            print(f"Planning failed: {exc}", file=sys.stderr)
            return 2
        print(
            json.dumps(
                {
                    "ok": True,
                    "project_id": args.project_id,
                    "status": result["project"]["status"],
                    "model": result["metadata"].get("model"),
                    "components": len(result["build_plan"]["components"]),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "review":
        from .integrations.deepseek import DeepSeekClient, DeepSeekError
        from .orchestrator import ProjectOrchestrator
        from .planner import HardwarePlanner
        from .schemas import SchemaError
        from .store import ProjectStore
        from .config import workspace_root

        store = ProjectStore(workspace_root())
        orchestrator = ProjectOrchestrator(
            store,
            HardwarePlanner(DeepSeekClient()),
        )
        try:
            result = orchestrator.review_project(args.project_id)
        except (DeepSeekError, SchemaError, KeyError, ValueError, FileNotFoundError) as exc:
            print(f"Review failed: {exc}", file=sys.stderr)
            return 2
        print(
            json.dumps(
                {
                    "ok": True,
                    "project_id": args.project_id,
                    "status": result["project"]["status"],
                    "model": result["metadata"].get("model"),
                    "components": len(result["build_plan"]["components"]),
                    "connections": len(result["build_plan"]["connections"]),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "apply-block":
        from .knowledge import ReferenceBlockError
        from .orchestrator import ProjectOrchestrator
        from .store import ProjectStore
        from .config import workspace_root

        store = ProjectStore(workspace_root())
        orchestrator = ProjectOrchestrator(store, planner=None)  # type: ignore[arg-type]
        try:
            result = orchestrator.apply_reference_block(
                args.project_id,
                args.block_name,
            )
        except (ReferenceBlockError, KeyError, ValueError) as exc:
            print(f"Apply block failed: {exc}", file=sys.stderr)
            return 2
        print(
            json.dumps(
                {
                    "ok": True,
                    "project_id": args.project_id,
                    "status": result["project"]["status"],
                    "block": result["metadata"]["block_id"],
                    "version": result["metadata"]["block_version"],
                    "components": len(result["build_plan"]["components"]),
                    "connections": len(result["build_plan"]["connections"]),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "eda-doctor":
        from .integrations.lceda import LcedaCliError, LcedaClient

        try:
            client = LcedaClient()
            environment = client.environment()
            report = {
                "ok": True,
                "executable": environment.executable,
                "version": environment.version,
                "doctor": client.doctor(),
                "mode": client.mode_query(),
            }
        except LcedaCliError as exc:
            print(
                json.dumps(
                    {"ok": False, "error": str(exc), "code": exc.code},
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 2
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(
                f"JLCEDA {report['version']} at {report['executable']}; "
                f"mode={report['mode']}; connected={report['doctor'].get('connected')}"
            )
        return 0

    parser.print_help()
    return 0
