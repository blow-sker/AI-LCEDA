from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from ai_lceda.integrations.deepseek import DeepSeekError, ModelResponse
from ai_lceda.orchestrator import ProjectOrchestrator
from ai_lceda.planner import HardwarePlanner
from ai_lceda.schemas import sample_design_response
from ai_lceda.store import ProjectStore


class FakePlanner:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail

    def create_design(self, project: dict[str, object]) -> dict[str, object]:
        if self.fail:
            raise DeepSeekError("simulated failure")
        payload = copy.deepcopy(sample_design_response())
        payload["metadata"] = {
            "provider": "deepseek",
            "model": "deepseek-chat",
            "request_id": "request-1",
            "usage": {"total_tokens": 123},
        }
        return payload


class OrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = ProjectStore(Path(self.temp_dir.name))
        self.project = self.store.create("做一块锂电池供电的 555 呼吸灯板")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_plan_writes_spec_plan_and_audit_log(self) -> None:
        result = ProjectOrchestrator(self.store, FakePlanner()).plan_project(
            self.project["id"]
        )

        self.assertEqual(result["project"]["status"], "planned")
        self.assertTrue(
            (self.store.project_dir(self.project["id"]) / "spec.json").is_file()
        )
        self.assertTrue(
            (self.store.project_dir(self.project["id"]) / "build-plan.json").is_file()
        )
        actions = (
            self.store.project_dir(self.project["id"]) / "actions.jsonl"
        ).read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(actions[-1])["status"], "completed")

    def test_plan_failure_is_persisted(self) -> None:
        with self.assertRaises(DeepSeekError):
            ProjectOrchestrator(self.store, FakePlanner(fail=True)).plan_project(
                self.project["id"]
            )

        project = self.store.get(self.project["id"])
        self.assertEqual(project["status"], "failed")
        self.assertEqual(project["events"][-1]["type"], "planning_failed")

    def test_hardware_planner_validates_model_output(self) -> None:
        class FakeClient:
            def complete_json(self, **kwargs: object) -> ModelResponse:
                return ModelResponse(
                    content=json.dumps(sample_design_response(), ensure_ascii=False),
                    model="deepseek-chat",
                    request_id="request-2",
                    usage={"total_tokens": 80},
                )

        result = HardwarePlanner(FakeClient()).create_design(self.project)

        self.assertEqual(result["project_id"], self.project["id"])
        self.assertEqual(result["metadata"]["model"], "deepseek-chat")
        self.assertEqual(len(result["build_plan"]["components"]), 2)

    def test_review_replaces_plan_and_preserves_previous_version(self) -> None:
        initial = ProjectOrchestrator(self.store, FakePlanner()).plan_project(
            self.project["id"]
        )
        self.assertEqual(initial["project"]["status"], "planned")

        class ReviewPlanner(FakePlanner):
            def review_design(
                self,
                project: dict[str, object],
                design: dict[str, object],
                *,
                review_notes: str = "",
            ) -> dict[str, object]:
                payload = copy.deepcopy(sample_design_response())
                payload["build_plan"]["connections"].append(
                    {"name": "GND", "endpoints": ["U1.GND"], "net_class": "ground"}
                )
                payload["metadata"] = {
                    "provider": "deepseek",
                    "model": "deepseek-chat",
                    "request_id": "review-1",
                }
                return payload

        result = ProjectOrchestrator(self.store, ReviewPlanner()).review_project(
            self.project["id"]
        )

        self.assertEqual(result["project"]["model"]["status"], "reviewed")
        self.assertEqual(len(result["build_plan"]["connections"]), 2)
        self.assertTrue(
            (
                self.store.project_dir(self.project["id"])
                / "build-plan.previous.json"
            ).is_file()
        )

    def test_apply_reference_block_is_deterministic(self) -> None:
        result = ProjectOrchestrator(
            self.store,
            planner=None,  # type: ignore[arg-type]
        ).apply_reference_block(self.project["id"], "555_breather")

        plan = result["build_plan"]
        self.assertEqual(result["project"]["model"]["provider"], "reference-library")
        self.assertEqual(len(plan["components"]), 26)
        self.assertEqual(len(plan["connections"]), 19)
        self.assertIn(
            {"name": "PWM_OUT", "endpoints": ["U2.3", "R8.1"]},
            [
                {
                    "name": net["name"],
                    "endpoints": net["endpoints"],
                }
                for net in plan["connections"]
            ],
        )


if __name__ == "__main__":
    unittest.main()
