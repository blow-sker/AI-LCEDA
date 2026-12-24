from __future__ import annotations

import json
import os
import unittest
from unittest.mock import patch

from ai_lceda.cli import build_parser, format_doctor
from ai_lceda.doctor import collect_environment


class DoctorTests(unittest.TestCase):
    def test_report_never_contains_api_key_value(self) -> None:
        secret = "unit-test-secret-value"
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": secret}, clear=False):
            report = collect_environment()
            serialized = json.dumps(report, ensure_ascii=False)

        self.assertNotIn(secret, serialized)
        self.assertTrue(report["checks"]["deepseek_api_key"]["configured"])

    def test_parser_accepts_doctor_json(self) -> None:
        args = build_parser().parse_args(["doctor", "--json"])

        self.assertEqual(args.command, "doctor")
        self.assertTrue(args.json)

    def test_human_output_reports_configuration_gaps(self) -> None:
        report = {
            "status": "needs-configuration",
            "environment": {"python_version": "3.14.0"},
            "checks": {
                "git": {"available": True, "value": "git version test"},
                "jlceda_cli": {"configured": False, "path": ""},
                "deepseek_api_key": {"configured": False},
            },
        }

        output = format_doctor(report)

        self.assertIn("set LCEDA_CLI_PATH", output)
        self.assertIn("DeepSeek API key: not configured", output)


if __name__ == "__main__":
    unittest.main()

