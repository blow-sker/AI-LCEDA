"""Minimal DeepSeek API client using only the Python standard library."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class DeepSeekError(RuntimeError):
    """Raised when the DeepSeek API cannot return a usable response."""


@dataclass(frozen=True)
class ModelResponse:
    content: str
    model: str
    request_id: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)


class DeepSeekClient:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int = 90,
        opener: Callable[..., Any] = urlopen,
    ) -> None:
        self._api_key = (api_key or os.environ.get("DEEPSEEK_API_KEY", "")).strip()
        self.base_url = (
            base_url
            or os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        ).rstrip("/")
        self.model = model or os.environ.get("DEEPSEEK_MODEL", "").strip()
        self.timeout = timeout
        self._opener = opener

    @property
    def configured(self) -> bool:
        return bool(self._api_key)

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
    ) -> ModelResponse:
        if not self._api_key:
            raise DeepSeekError(
                "DEEPSEEK_API_KEY is not configured; add it to the local .env file"
            )

        payload: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "stream": False,
        }
        if self.model:
            payload["model"] = self.model
        else:
            payload["model"] = "deepseek-chat"

        request = Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with self._opener(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:800]
            raise DeepSeekError(
                f"DeepSeek API returned HTTP {exc.code}: {detail}"
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise DeepSeekError(f"DeepSeek API request failed: {exc}") from exc

        try:
            data = json.loads(body)
            choice = data["choices"][0]
            content = choice["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise DeepSeekError("DeepSeek API returned an invalid response envelope") from exc

        if not isinstance(content, str) or not content.strip():
            raise DeepSeekError("DeepSeek API returned empty content")
        return ModelResponse(
            content=content,
            model=str(data.get("model") or payload["model"]),
            request_id=data.get("id"),
            usage=data.get("usage") if isinstance(data.get("usage"), dict) else {},
        )


def extract_json_object(content: str) -> dict[str, Any]:
    """Extract a JSON object from plain output or a fenced model response."""

    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise DeepSeekError("model output did not contain a JSON object")
        try:
            value = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise DeepSeekError(f"model output contained invalid JSON: {exc}") from exc

    if not isinstance(value, dict):
        raise DeepSeekError("model output must be a JSON object")
    return value

