"""Local HTTP API and static workbench for AI-LCEDA."""

from __future__ import annotations

import json
import mimetypes
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from . import __version__
from .config import workspace_root
from .doctor import collect_environment
from .store import ProjectStore


MAX_REQUEST_BYTES = 64 * 1024
WEB_ROOT = Path(__file__).with_name("web")
PROJECT_PLAN_PATTERN = re.compile(r"^/api/projects/([0-9a-f]{32})/plan$")


class AppHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], store: ProjectStore) -> None:
        super().__init__(server_address, AI_LCEDAHandler)
        self.store = store
        self.app_version = __version__


class AI_LCEDAHandler(BaseHTTPRequestHandler):
    server: AppHTTPServer

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/health":
            self._json(HTTPStatus.OK, {"ok": True, "version": self.server.app_version})
            return
        if path == "/api/status":
            self._json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "version": self.server.app_version,
                    "workspace": str(self.server.store.root).replace("\\", "/"),
                    "environment": collect_environment(),
                },
            )
            return
        if path == "/api/projects":
            self._json(HTTPStatus.OK, {"ok": True, "projects": self.server.store.list()})
            return
        if path.startswith("/api/projects/"):
            project_id = path.removeprefix("/api/projects/")
            try:
                project = self.server.store.get(project_id)
            except (KeyError, ValueError):
                self._json(
                    HTTPStatus.NOT_FOUND,
                    {"ok": False, "error": "PROJECT_NOT_FOUND"},
                )
                return
            self._json(HTTPStatus.OK, {"ok": True, "project": project})
            return

        self._static(path)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        plan_match = PROJECT_PLAN_PATTERN.fullmatch(path)
        if plan_match:
            self._plan_project(plan_match.group(1))
            return
        if path != "/api/projects":
            self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "NOT_FOUND"})
            return

        try:
            payload = self._read_json()
            requirement = payload.get("requirement", "")
            if not isinstance(requirement, str):
                raise ValueError("requirement must be a string")
            project = self.server.store.create(requirement)
        except (json.JSONDecodeError, ValueError) as exc:
            self._json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": "INVALID_REQUEST", "message": str(exc)},
            )
            return

        self._json(HTTPStatus.CREATED, {"ok": True, "project": project})

    def _plan_project(self, project_id: str) -> None:
        from .integrations.deepseek import DeepSeekClient, DeepSeekError
        from .orchestrator import ProjectOrchestrator
        from .planner import HardwarePlanner
        from .schemas import SchemaError

        try:
            orchestrator = ProjectOrchestrator(
                self.server.store,
                HardwarePlanner(DeepSeekClient()),
            )
            result = orchestrator.plan_project(project_id)
        except KeyError:
            self._json(
                HTTPStatus.NOT_FOUND,
                {"ok": False, "error": "PROJECT_NOT_FOUND"},
            )
            return
        except DeepSeekError as exc:
            self._json(
                HTTPStatus.BAD_REQUEST,
                {
                    "ok": False,
                    "error": "MODEL_CONFIGURATION_OR_REQUEST_FAILED",
                    "message": str(exc),
                },
            )
            return
        except (SchemaError, ValueError) as exc:
            self._json(
                HTTPStatus.UNPROCESSABLE_ENTITY,
                {
                    "ok": False,
                    "error": "INVALID_MODEL_OUTPUT",
                    "message": str(exc),
                },
            )
            return

        self._json(HTTPStatus.OK, {"ok": True, **result})

    def _read_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid content length") from exc
        if length <= 0:
            raise ValueError("request body is required")
        if length > MAX_REQUEST_BYTES:
            raise ValueError("request body is too large")
        value = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("request body must be a JSON object")
        return value

    def _static(self, request_path: str) -> None:
        relative = unquote(request_path).lstrip("/") or "index.html"
        candidate = (WEB_ROOT / relative).resolve()
        try:
            candidate.relative_to(WEB_ROOT.resolve())
        except ValueError:
            self._json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "NOT_FOUND"})
            return
        if not candidate.is_file():
            candidate = WEB_ROOT / "index.html"
        content = candidate.read_bytes()
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def _json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format: str, *args: object) -> None:
        return


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    workspace: Path | None = None,
) -> AppHTTPServer:
    store = ProjectStore(workspace or workspace_root())
    return AppHTTPServer((host, port), store)
