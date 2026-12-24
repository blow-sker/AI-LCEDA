"""Project-level orchestration for planning and future EDA execution."""

from __future__ import annotations

from typing import Any

from .planner import HardwarePlanner
from .store import ProjectStore


class ProjectOrchestrator:
    def __init__(self, store: ProjectStore, planner: HardwarePlanner) -> None:
        self.store = store
        self.planner = planner

    def plan_project(self, project_id: str) -> dict[str, Any]:
        project = self.store.get(project_id)
        self.store.update(project_id, status="planning", stage="requirements")
        self.store.add_event(
            project_id,
            "planning_started",
            "DeepSeek hardware planning started.",
        )
        self.store.append_action(
            project_id,
            {
                "type": "model_call",
                "provider": "deepseek",
                "status": "started",
            },
        )

        try:
            design = self.planner.create_design(project)
            metadata = design.pop("metadata", {})
            spec_path = self.store.write_json(project_id, "spec.json", design["spec"])
            plan_path = self.store.write_json(
                project_id,
                "build-plan.json",
                design["build_plan"],
            )

            updated = self.store.update(
                project_id,
                status="planned",
                stage="selection",
                model={
                    "provider": "deepseek",
                    "status": "completed",
                    "name": metadata.get("model"),
                    "request_id": metadata.get("request_id"),
                    "usage": metadata.get("usage") or {},
                },
                artifacts={
                    **project.get("artifacts", {}),
                    "spec": spec_path.name,
                    "build_plan": plan_path.name,
                },
            )
            self.store.add_event(
                project_id,
                "planning_completed",
                "Hardware specification and build plan generated.",
            )
            self.store.append_action(
                project_id,
                {
                    "type": "model_call",
                    "provider": "deepseek",
                    "model": metadata.get("model"),
                    "request_id": metadata.get("request_id"),
                    "usage": metadata.get("usage") or {},
                    "status": "completed",
                },
            )
            return {
                "project": updated,
                "spec": design["spec"],
                "build_plan": design["build_plan"],
                "metadata": metadata,
            }
        except Exception as exc:
            self.store.update(project_id, status="failed", stage="requirements")
            self.store.add_event(
                project_id,
                "planning_failed",
                f"{type(exc).__name__}: {exc}",
            )
            self.store.append_action(
                project_id,
                {
                    "type": "model_call",
                    "provider": "deepseek",
                    "status": "failed",
                    "error": {
                        "type": type(exc).__name__,
                        "message": str(exc),
                    },
                },
            )
            raise

