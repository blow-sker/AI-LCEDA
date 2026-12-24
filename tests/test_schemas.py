from __future__ import annotations

import copy
import unittest

from ai_lceda.schemas import SchemaError, sample_design_response, validate_design_response


class SchemaTests(unittest.TestCase):
    def test_sample_design_is_valid(self) -> None:
        result = validate_design_response(
            sample_design_response(),
            project_id="a" * 32,
        )

        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["project_id"], "a" * 32)
        self.assertGreaterEqual(len(result["build_plan"]["components"]), 1)

    def test_missing_components_is_rejected(self) -> None:
        payload = copy.deepcopy(sample_design_response())
        payload["build_plan"]["components"] = []

        with self.assertRaisesRegex(SchemaError, "components must not be empty"):
            validate_design_response(payload)

    def test_component_quantity_must_be_positive_integer(self) -> None:
        payload = copy.deepcopy(sample_design_response())
        payload["build_plan"]["components"][0]["quantity"] = 0

        with self.assertRaisesRegex(SchemaError, "positive integer"):
            validate_design_response(payload)


if __name__ == "__main__":
    unittest.main()

