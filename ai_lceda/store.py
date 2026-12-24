"""File-backed project records for the local AI-LCEDA workbench."""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


PROJECT_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


def _now() -> str:
    return datetime.now(UTC).isoformat()


class ProjectStore:
    """Store project manifests as plain JSON files under the local workspace."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.projects_dir = self.root / "projects"
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def _project_file(self, project_id: str) -> Path:
        if not PROJECT_ID_PATTERN.fullmatch(project_id):
            raise ValueError("invalid project id")
        return self.projects_dir / project_id / "project.json"

    def project_dir(self, project_id: str) -> Path:
        if not PROJECT_ID_PATTERN.fullmatch(project_id):
            raise ValueError("invalid project id")
        return self.projects_dir / project_id

    def artifacts_dir(self, project_id: str) -> Path:
        path = self.project_dir(project_id) / "artifacts"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def create(self, requirement: str) -> dict[str, Any]:
        requirement = " ".join(requirement.strip().split())
        if len(requirement) < 8:
            raise ValueError("requirement must contain at least 8 characters")
        if len(requirement) > 4000:
            raise ValueError("requirement must not exceed 4000 characters")

        project_id = uuid.uuid4().hex
        now = _now()
        title = requirement[:32] + ("…" if len(requirement) > 32 else "")
        record: dict[str, Any] = {
            "schema_version": 1,
            "id": project_id,
            "title": title,
            "requirement": requirement,
            "status": "planned",
            "stage": "requirements",
            "created_at": now,
            "updated_at": now,
            "model": {
                "provider": "deepseek",
                "status": "not_executed",
            },
            "events": [
                {
                    "type": "project_created",
                    "message": "Project requirement recorded locally.",
                    "at": now,
                }
            ],
        }

        project_dir = self.projects_dir / project_id
        project_dir.mkdir(parents=True, exist_ok=False)
        self._write(project_id, record)
        return record

    def get(self, project_id: str) -> dict[str, Any]:
        path = self._project_file(project_id)
        if not path.is_file():
            raise KeyError(project_id)
        return json.loads(path.read_text(encoding="utf-8"))

    def list(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for path in self.projects_dir.glob("*/project.json"):
            try:
                records.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return sorted(records, key=lambda item: item["updated_at"], reverse=True)

    def add_event(self, project_id: str, event_type: str, message: str) -> dict[str, Any]:
        record = self.get(project_id)
        now = _now()
        record["updated_at"] = now
        record["events"].append({"type": event_type, "message": message, "at": now})
        self._write(project_id, record)
        return record

    def update(self, project_id: str, **changes: Any) -> dict[str, Any]:
        record = self.get(project_id)
        forbidden = {"id", "created_at", "schema_version"}
        invalid = forbidden.intersection(changes)
        if invalid:
            raise ValueError(f"cannot update fields: {', '.join(sorted(invalid))}")
        record.update(changes)
        record["updated_at"] = _now()
        self._write(project_id, record)
        return record

    def write_json(self, project_id: str, filename: str, payload: Any) -> Path:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*\.json", filename):
            raise ValueError("artifact filename must be a simple .json name")
        if filename == "project.json":
            if not isinstance(payload, dict):
                raise ValueError("project record must be an object")
            self._write(project_id, payload)
            return self._project_file(project_id)

        path = self.project_dir(project_id) / filename
        temp_path = path.with_suffix(path.suffix + ".tmp")
        temp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(path)
        return path

    def read_json(self, project_id: str, filename: str) -> Any:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*\.json", filename):
            raise ValueError("artifact filename must be a simple .json name")
        path = self.project_dir(project_id) / filename
        if not path.is_file():
            raise FileNotFoundError(path)
        return json.loads(path.read_text(encoding="utf-8"))

    def append_action(
        self,
        project_id: str,
        event: dict[str, Any],
    ) -> Path:
        path = self.project_dir(project_id) / "actions.jsonl"
        payload = {"at": _now(), **event}
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return path

    def _write(self, project_id: str, record: dict[str, Any]) -> None:
        path = self._project_file(project_id)
        temp_path = path.with_suffix(".json.tmp")
        temp_path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(path)
