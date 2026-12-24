from __future__ import annotations

import json
import unittest
from urllib.request import Request

from ai_lceda.integrations.deepseek import (
    DeepSeekClient,
    DeepSeekError,
    extract_json_object,
)


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


class DeepSeekClientTests(unittest.TestCase):
    def test_complete_json_sends_expected_request(self) -> None:
        captured: dict[str, object] = {}

        def opener(request: Request, timeout: int) -> FakeResponse:
            captured["url"] = request.full_url
            captured["authorization"] = request.get_header("Authorization")
            captured["body"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse(
                {
                    "id": "request-1",
                    "model": "deepseek-chat",
                    "choices": [{"message": {"content": '{"ok": true}'}}],
                    "usage": {"total_tokens": 42},
                }
            )

        client = DeepSeekClient(
            api_key="test-secret",
            base_url="https://example.test",
            model="deepseek-chat",
            timeout=12,
            opener=opener,
        )
        response = client.complete_json(
            system_prompt="system",
            user_prompt="user",
        )

        self.assertEqual(captured["url"], "https://example.test/chat/completions")
        self.assertEqual(captured["authorization"], "Bearer test-secret")
        self.assertEqual(captured["timeout"], 12)
        self.assertEqual(captured["body"]["response_format"], {"type": "json_object"})
        self.assertEqual(response.request_id, "request-1")
        self.assertEqual(response.usage["total_tokens"], 42)

    def test_missing_key_fails_without_network_call(self) -> None:
        client = DeepSeekClient(api_key="", opener=lambda *args, **kwargs: None)

        with self.assertRaisesRegex(DeepSeekError, "DEEPSEEK_API_KEY"):
            client.complete_json(system_prompt="system", user_prompt="user")

    def test_extracts_fenced_json(self) -> None:
        result = extract_json_object('```json\n{"spec": {}, "build_plan": {}}\n```')

        self.assertEqual(result, {"spec": {}, "build_plan": {}})


if __name__ == "__main__":
    unittest.main()

