"""Safe adapter around the installed JLCEDA Pro command-line client."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence


class LcedaCliError(RuntimeError):
    """Raised when the CLI cannot execute or reports a failed envelope."""

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LcedaEnvironment:
    executable: str
    version: str


def find_lceda_executable(configured: str | None = None) -> str:
    candidate = (configured or os.environ.get("LCEDA_CLI_PATH", "")).strip()
    if candidate:
        path = Path(candidate).expanduser()
        if path.is_file():
            return str(path.resolve()).replace("\\", "/")
        raise LcedaCliError(f"LCEDA_CLI_PATH does not point to a file: {candidate}")

    for command in ("lceda-pro", "easyeda-pro"):
        executable = shutil.which(command)
        if executable:
            return str(Path(executable).resolve()).replace("\\", "/")
    raise LcedaCliError(
        "JLCEDA/EasyEDA Pro CLI was not found; set LCEDA_CLI_PATH in .env"
    )


class LcedaClient:
    def __init__(self, executable: str | Path | None = None, *, timeout: int = 60) -> None:
        self.executable = find_lceda_executable(str(executable) if executable else None)
        self.timeout = timeout

    def _execute(
        self,
        arguments: Sequence[str],
        *,
        timeout: int | None = None,
    ) -> subprocess.CompletedProcess[str]:
        creation_flags = (
            subprocess.CREATE_NO_WINDOW
            if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW")
            else 0
        )
        try:
            return subprocess.run(
                [self.executable, *arguments],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout or self.timeout,
                creationflags=creation_flags,
            )
        except subprocess.TimeoutExpired as exc:
            raise LcedaCliError(
                f"JLCEDA CLI timed out after {timeout or self.timeout}s: "
                + " ".join(arguments[:3])
            ) from exc
        except OSError as exc:
            raise LcedaCliError(f"Unable to launch JLCEDA CLI: {exc}") from exc

    def _json_command(
        self,
        arguments: Sequence[str],
        *,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        result = self._execute(arguments, timeout=timeout)
        output = "\n".join(part for part in (result.stdout, result.stderr) if part).strip()
        try:
            start = output.index("{")
            end = output.rindex("}")
            envelope = json.loads(output[start : end + 1])
        except (ValueError, json.JSONDecodeError) as exc:
            raise LcedaCliError(
                f"JLCEDA CLI returned invalid JSON for {arguments[0]}: "
                f"{output[:500] or '(empty output)'}"
            ) from exc

        if not isinstance(envelope, dict):
            raise LcedaCliError("JLCEDA CLI response envelope must be an object")
        if not envelope.get("ok"):
            error = envelope.get("error") if isinstance(envelope.get("error"), dict) else {}
            raise LcedaCliError(
                str(error.get("message") or "JLCEDA CLI command failed"),
                code=str(error.get("code") or "UNKNOWN") if error.get("code") else None,
            )
        return envelope

    def environment(self) -> LcedaEnvironment:
        result = self._execute(["--help"], timeout=20)
        output = "\n".join(part for part in (result.stdout, result.stderr) if part)
        version_match = re.search(r"(?:JLCEDA|EasyEDA) Pro\s+([^\s]+)", output)
        if not version_match:
            raise LcedaCliError("Unable to determine JLCEDA CLI version from --help")
        return LcedaEnvironment(
            executable=self.executable,
            version=version_match.group(1),
        )

    def doctor(self) -> dict[str, Any]:
        envelope = self._json_command(["doctor"])
        value = envelope.get("value")
        return value if isinstance(value, dict) else {"value": value}

    def mode_query(self, session_id: str | None = None) -> str:
        arguments = ["mode", "query"]
        if session_id:
            arguments.extend(["--session", str(session_id)])
        envelope = self._json_command(arguments)
        value = envelope.get("value")
        if not isinstance(value, dict) or not value.get("mode"):
            raise LcedaCliError("mode query response did not include a mode")
        return str(value["mode"])

    def mode_switch(self, session_id: str, target: str) -> dict[str, Any]:
        normalized = target.strip().lower().replace("-", "_")
        if normalized not in {"online", "half_offline", "offline"}:
            raise ValueError("mode target must be online, half_offline, or offline")
        envelope = self._json_command(
            [
                "mode",
                "switch",
                "--session",
                str(session_id),
                "--target",
                normalized,
            ],
            timeout=90,
        )
        value = envelope.get("value")
        return value if isinstance(value, dict) else {"value": value}

    def open_session(
        self,
        *,
        path: str | None = None,
        headless: bool = True,
        mode: str | None = None,
        timeout: int = 60,
    ) -> dict[str, Any]:
        arguments = ["open", "--headless", str(headless).lower()]
        if path:
            arguments.extend(["--path", str(Path(path)).replace("\\", "/")])
        if mode:
            arguments.extend(["--mode", mode])
        envelope = self._json_command(arguments, timeout=timeout)
        value = envelope.get("value")
        if not isinstance(value, dict) or not value.get("sessionId"):
            raise LcedaCliError("open did not return a sessionId")
        return value

    def list_sessions(self) -> list[dict[str, Any]]:
        envelope = self._json_command(["session", "list"])
        value = envelope.get("value")
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            for key in ("sessions", "items"):
                items = value.get(key)
                if isinstance(items, list):
                    return [item for item in items if isinstance(item, dict)]
        return []

    def close_session(self, session_id: str, *, destroy: bool = True) -> dict[str, Any]:
        envelope = self._json_command(
            [
                "session",
                "close",
                "--session",
                str(session_id),
                "--destroy",
                str(destroy).lower(),
            ]
        )
        return envelope.get("value") if isinstance(envelope.get("value"), dict) else {}

    def invoke(
        self,
        session_id: str,
        *,
        code: str | None = None,
        code_file: str | None = None,
        arguments: dict[str, Any] | None = None,
        timeout_ms: int = 60_000,
    ) -> Any:
        if bool(code) == bool(code_file):
            raise ValueError("provide exactly one of code or code_file")
        command = [
            "invoke",
            "--session",
            str(session_id),
            "--timeout",
            str(timeout_ms),
        ]
        if code_file:
            command.extend(["--code-file", str(Path(code_file)).replace("\\", "/")])
        else:
            command.extend(["--code", str(code)])
        if arguments is not None:
            if not isinstance(arguments, dict):
                raise ValueError("arguments must be a JSON object")
            command.extend(
                ["--args", json.dumps(arguments, ensure_ascii=False, separators=(",", ":"))]
            )
        return self._json_command(command, timeout=max(10, timeout_ms // 1000 + 5)).get(
            "value"
        )

    def runtime_info(self, session_id: str) -> dict[str, Any]:
        value = self.invoke(
            session_id,
            code=(
                "return {"
                "version: eda.sys_Environment.getEditorCurrentVersion(),"
                "isClient: eda.sys_Environment.isClient(),"
                "isHalfOfflineMode: eda.sys_Environment.isHalfOfflineMode()"
                "};"
            ),
        )
        if not isinstance(value, dict):
            raise LcedaCliError("runtime info invocation did not return an object")
        if value.get("ok") is False:
            raise LcedaCliError(str(value.get("error") or "runtime info failed"))
        return value

    def create_project(
        self,
        session_id: str,
        *,
        friendly_name: str,
        project_name: str,
        description: str = "",
    ) -> dict[str, Any]:
        code = """
const args = __CLI__.args;
const projectUuid = await eda.dmt_Project.createProject(
  args.friendlyName,
  args.projectName,
  undefined,
  undefined,
  args.description,
);
if (!projectUuid) throw new Error('DMT_Project.createProject returned no UUID');
const ready = await eda.dmt_Project.waitForReady(projectUuid, 60000);
return { projectUuid, ready };
"""
        value = self.invoke(
            session_id,
            code=code,
            arguments={
                "friendlyName": friendly_name,
                "projectName": project_name,
                "description": description,
            },
            timeout_ms=75_000,
        )
        if not isinstance(value, dict) or not value.get("projectUuid"):
            raise LcedaCliError("create project invocation returned no projectUuid")
        return value

    def doc_api(
        self,
        *,
        search: str | None = None,
        class_name: str | None = None,
        method_name: str | None = None,
    ) -> dict[str, Any]:
        arguments = ["doc", "api"]
        if search:
            if class_name or method_name:
                raise ValueError("search cannot be combined with class_name or method_name")
            arguments.extend(["--search", search])
        else:
            if not class_name:
                raise ValueError("progressive doc query requires search or class_name")
            arguments.extend(["--class-name", class_name])
            if method_name:
                arguments.extend(["--method-name", method_name])
        envelope = self._json_command(arguments)
        value = envelope.get("value")
        return value if isinstance(value, dict) else {"value": value}

    def validate_format(self, file_path: str | Path) -> dict[str, Any]:
        envelope = self._json_command(
            [
                "format",
                "validate",
                "--file",
                str(Path(file_path).resolve()).replace("\\", "/"),
            ],
            timeout=120,
        )
        value = envelope.get("value")
        if not isinstance(value, dict):
            raise LcedaCliError("format validate returned no result object")
        if value.get("ok") is False:
            problems = value.get("problems") or []
            raise LcedaCliError(
                f"generated source validation failed with {len(problems)} problem(s)"
            )
        return value
