from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_lceda.integrations.lceda import LcedaCliError, LcedaClient


def completed(payload: dict[str, object], returncode: int = 0):
    return subprocess.CompletedProcess(
        args=["lceda-pro"],
        returncode=returncode,
        stdout=json.dumps(payload),
        stderr="",
    )


class LcedaClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        executable = Path(self.temp_dir.name) / "lceda-pro.exe"
        executable.write_bytes(b"")
        self.client = LcedaClient(executable)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_doctor_returns_value(self) -> None:
        payload = {
            "ok": True,
            "value": {
                "connected": False,
                "endpoint": "test",
                "versionMatch": None,
            },
        }
        with patch.object(self.client, "_execute", return_value=completed(payload)):
            result = self.client.doctor()

        self.assertFalse(result["connected"])

    def test_failed_envelope_preserves_error_code(self) -> None:
        payload = {
            "ok": False,
            "error": {"code": "REQUEST_TIMEOUT", "message": "timed out"},
        }
        with patch.object(self.client, "_execute", return_value=completed(payload)):
            with self.assertRaises(LcedaCliError) as context:
                self.client.mode_query()

        self.assertEqual(context.exception.code, "REQUEST_TIMEOUT")
        self.assertIn("timed out", str(context.exception))

    def test_invoke_rejects_empty_source(self) -> None:
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.client.invoke("session-1")

    def test_environment_parses_version(self) -> None:
        result = subprocess.CompletedProcess(
            args=["lceda-pro"],
            returncode=0,
            stdout="\nJLCEDA Pro 4.1.140.8cc86230\n",
            stderr="",
        )
        with patch.object(self.client, "_execute", return_value=result):
            environment = self.client.environment()

        self.assertEqual(environment.version, "4.1.140.8cc86230")

    def test_mode_switch_target_is_validated(self) -> None:
        with self.assertRaisesRegex(ValueError, "mode target"):
            self.client.mode_switch("session-1", "invalid")


if __name__ == "__main__":
    unittest.main()
