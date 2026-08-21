from __future__ import annotations

import json
from dataclasses import dataclass

import httpx


class BailianError(RuntimeError):
    """Base error for Bailian configuration and response failures."""


class BailianConfigurationError(BailianError):
    """Raised when required Bailian configuration is missing."""


class BailianResponseError(BailianError):
    """Raised when Bailian returns an unusable response."""


@dataclass(slots=True)
class BailianResponse:
    content: str
    parsed: dict
    raw: dict


@dataclass(slots=True)
class BailianClient:
    api_key: str
    base_url: str
    timeout: float = 60.0
    transport: httpx.BaseTransport | None = None

    def __post_init__(self) -> None:
        if not self.api_key.strip():
            raise BailianConfigurationError("BAILIAN_API_KEY is required")
        if not self.base_url.strip():
            raise BailianConfigurationError("BAILIAN_BASE_URL is required")

    def chat_completion(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float | None = None,
    ) -> BailianResponse:
        try:
            with httpx.Client(base_url=self.base_url, timeout=self.timeout, transport=self.transport) as client:
                payload: dict[str, object] = {"model": model, "messages": messages}
                if temperature is not None:
                    payload["temperature"] = temperature
                response = client.post(
                    "/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as error:
            raise BailianResponseError("Bailian request failed") from error

        try:
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
            raise BailianResponseError("Bailian response content must be valid JSON") from error

        if not isinstance(parsed, dict):
            raise BailianResponseError("Bailian response JSON must be an object")

        return BailianResponse(content=content, parsed=parsed, raw=data)
