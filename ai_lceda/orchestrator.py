"""Project-level orchestration for planning and future EDA execution."""

from __future__ import annotations

from typing import Any

from .knowledge import ReferenceBlockLibrary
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

    def review_project(self, project_id: str) -> dict[str, Any]:
        project = self.store.get(project_id)
        previous_spec = self.store.read_json(project_id, "spec.json")
        previous_plan = self.store.read_json(project_id, "build-plan.json")
        self.store.update(project_id, status="reviewing", stage="selection")
        self.store.add_event(
            project_id,
            "design_review_started",
            "Electrical completeness review started.",
        )
        self.store.append_action(
            project_id,
            {
                "type": "design_review",
                "provider": "deepseek",
                "status": "started",
            },
        )

        try:
            revised = self.planner.review_design(
                project,
                {"spec": previous_spec, "build_plan": previous_plan},
            )
            metadata = revised.pop("metadata", {})
            self.store.write_json(project_id, "spec.previous.json", previous_spec)
            self.store.write_json(
                project_id,
                "build-plan.previous.json",
                previous_plan,
            )
            spec_path = self.store.write_json(project_id, "spec.json", revised["spec"])
            plan_path = self.store.write_json(
                project_id,
                "build-plan.json",
                revised["build_plan"],
            )
            updated = self.store.update(
                project_id,
                status="planned",
                stage="selection",
                model={
                    "provider": "deepseek",
                    "status": "reviewed",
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
                "design_review_completed",
                "Electrical review produced a revised specification and build plan.",
            )
            self.store.append_action(
                project_id,
                {
                    "type": "design_review",
                    "provider": "deepseek",
                    "model": metadata.get("model"),
                    "request_id": metadata.get("request_id"),
                    "usage": metadata.get("usage") or {},
                    "status": "completed",
                },
            )
            return {
                "project": updated,
                "spec": revised["spec"],
                "build_plan": revised["build_plan"],
                "metadata": metadata,
            }
        except Exception as exc:
            self.store.update(project_id, status="failed", stage="selection")
            self.store.add_event(
                project_id,
                "design_review_failed",
                f"{type(exc).__name__}: {exc}",
            )
            self.store.append_action(
                project_id,
                {
                    "type": "design_review",
                    "provider": "deepseek",
                    "status": "failed",
                    "error": {"type": type(exc).__name__, "message": str(exc)},
                },
            )
            raise

    def apply_reference_block(
        self,
        project_id: str,
        block_name: str,
        *,
        library: ReferenceBlockLibrary | None = None,
    ) -> dict[str, Any]:
        project = self.store.get(project_id)
        block_library = library or ReferenceBlockLibrary()
        design = block_library.instantiate(block_name, project_id)
        metadata = design.pop("metadata")

        project_dir = self.store.project_dir(project_id)
        if (project_dir / "spec.json").is_file():
            self.store.write_json(
                project_id,
                "spec.before-block.json",
                self.store.read_json(project_id, "spec.json"),
            )
        if (project_dir / "build-plan.json").is_file():
            self.store.write_json(
                project_id,
                "build-plan.before-block.json",
                self.store.read_json(project_id, "build-plan.json"),
            )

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
                "provider": "reference-library",
                "status": "verified",
                "name": metadata["block_id"],
                "version": metadata["block_version"],
            },
            artifacts={
                **project.get("artifacts", {}),
                "spec": spec_path.name,
                "build_plan": plan_path.name,
            },
        )
        self.store.add_event(
            project_id,
            "reference_block_applied",
            f"Verified reference block {metadata['block_id']} "
            f"v{metadata['block_version']} applied.",
        )
        self.store.append_action(
            project_id,
            {
                "type": "reference_block",
                "block_id": metadata["block_id"],
                "block_version": metadata["block_version"],
                "status": "completed",
            },
        )
        return {
            "project": updated,
            "spec": design["spec"],
            "build_plan": design["build_plan"],
            "metadata": metadata,
        }
