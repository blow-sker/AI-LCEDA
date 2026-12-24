from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ai_lceda.store import ProjectStore


class ProjectStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = ProjectStore(Path(self.temp_dir.name))

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_create_persists_and_lists_project(self) -> None:
        project = self.store.create("做一块 USB-C 供电的环境采集板")

        loaded = self.store.get(project["id"])
        listed = self.store.list()

        self.assertEqual(loaded["requirement"], "做一块 USB-C 供电的环境采集板")
        self.assertEqual(loaded["stage"], "requirements")
        self.assertEqual(listed[0]["id"], project["id"])

    def test_rejects_short_requirement(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least 8"):
            self.store.create("太短")

    def test_rejects_invalid_project_id(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid project id"):
            self.store.get("../../secret")


if __name__ == "__main__":
    unittest.main()

