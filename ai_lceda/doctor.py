"""Read-only environment checks for the AI-LCEDA development workstation."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _run_version(command: list[str]) -> tuple[bool, str]:
    executable = shutil.which(command[0])
    if not executable:
        return False, ""
    try:
        result = subprocess.run(
            [executable, *command[1:]],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False, ""
    output = (result.stdout or result.stderr).strip().splitlines()
    return result.returncode == 0, output[0] if output else ""


def _find_jlceda_cli() -> tuple[bool, str]:
    configured = os.environ.get("LCEDA_CLI_PATH", "").strip()
    if configured and Path(configured).is_file():
        return True, str(Path(configured).resolve()).replace("\\", "/")

    for command in ("lceda-pro", "easyeda-pro"):
        executable = shutil.which(command)
        if executable:
            return True, str(Path(executable).resolve()).replace("\\", "/")
    return False, ""


def collect_environment() -> dict[str, Any]:
    """Return a secret-free snapshot of the local development environment."""

    git_available, git_version = _run_version(["git", "--version"])
    jlceda_configured, jlceda_path = _find_jlceda_cli()
    deepseek_configured = bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())

    checks: dict[str, dict[str, Any]] = {
        "git": {
            "available": git_available,
            "value": git_version,
        },
        "jlceda_cli": {
            "configured": jlceda_configured,
            "path": jlceda_path,
        },
        "deepseek_api_key": {
            "configured": deepseek_configured,
        },
    }
    status = "ready" if all(
        (
            git_available,
            jlceda_configured,
            deepseek_configured,
        )
    ) else "needs-configuration"

    return {
        "status": status,
        "environment": {
            "os": platform.system(),
            "python_version": platform.python_version(),
            "architecture": platform.machine(),
        },
        "checks": checks,
    }

