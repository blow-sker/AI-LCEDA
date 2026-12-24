"""Local configuration helpers for AI-LCEDA."""

from __future__ import annotations

import os
from pathlib import Path


def load_dotenv(path: Path | None = None) -> list[str]:
    """Load a small .env file without overriding existing environment values."""

    env_path = path or Path.cwd() / ".env"
    if not env_path.is_file():
        return []

    loaded: list[str] = []
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if not key or not key.replace("_", "").isalnum():
            continue
        if key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded


def workspace_root() -> Path:
    configured = os.environ.get("AI_LCEDA_WORKSPACE", "").strip()
    return Path(configured or "workspace").expanduser().resolve()

