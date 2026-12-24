from __future__ import annotations

import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

from ai_lceda.server import create_server


class ServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.server = create_server(port=0, workspace=Path(self.temp_dir.name))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address
        self.base_url = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.temp_dir.cleanup()

    def test_serves_workbench(self) -> None:
        with urlopen(f"{self.base_url}/", timeout=5) as response:
            html = response.read().decode("utf-8")

        self.assertIn("AI-LCEDA 本地工作台", html)
        plain_text = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", html))
        self.assertIn("consciouscurrent", plain_text)
        self.assertIn("开始硬件开发", html)
        self.assertIn("fluid-background.js", html)
        self.assertIn('id="showcase"', html)
        self.assertIn('id="agent-canvas"', html)
        self.assertIn('id="cli"', html)

    def test_serves_fluid_background_script(self) -> None:
        with urlopen(f"{self.base_url}/fluid-background.js", timeout=5) as response:
            script = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn("requestAnimationFrame", script)

    def test_serves_hero_background_video(self) -> None:
        with urlopen(f"{self.base_url}/assets/hero-ai-loop.mp4", timeout=5) as response:
            video = response.read(32)

        self.assertEqual(response.status, 200)
        self.assertIn("video/mp4", response.headers.get_content_type())
        self.assertGreater(len(video), 16)

    def test_created_project_is_returned_by_api(self) -> None:
        body = json.dumps(
            {"requirement": "做一块 USB-C 供电的 ESP32 环境采集板"},
            ensure_ascii=False,
        ).encode("utf-8")
        request = Request(
            f"{self.base_url}/api/projects",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            created = json.loads(response.read().decode("utf-8"))

        with urlopen(
            f"{self.base_url}/api/projects/{created['project']['id']}",
            timeout=5,
        ) as response:
            loaded = json.loads(response.read().decode("utf-8"))

        self.assertEqual(loaded["project"]["id"], created["project"]["id"])


if __name__ == "__main__":
    unittest.main()
