from __future__ import annotations

import json

import httpx

from app.core.config import Settings
from app.llm.bailian_client import BailianClient


def test_settings_expose_bailian_fields(monkeypatch):
    monkeypatch.setenv("BAILIAN_API_KEY", "test-key")
    monkeypatch.setenv("BAILIAN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    settings = Settings()

    assert settings.bailian_api_key == "test-key"
    assert settings.bailian_base_url.endswith("/compatible-mode/v1")
    assert settings.bailian_qwen_model == "qwen3.7-plus"
    assert settings.bailian_deepseek_model == "deepseek-v4-pro"


def test_client_posts_to_openai_compatible_endpoint():
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content.decode())
        return httpx.Response(200, json={"choices": [{"message": {"content": "{\"answer\": \"ok\"}"}}]})

    client = BailianClient(
        api_key="test-key",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        transport=httpx.MockTransport(handler),
    )

    response = client.chat_completion(
        model="deepseek-v4-pro",
        messages=[{"role": "user", "content": "hello"}],
    )

    assert seen["url"].endswith("/chat/completions")
    assert seen["body"]["model"] == "deepseek-v4-pro"
    assert response.content == '{"answer": "ok"}'
    assert response.parsed == {"answer": "ok"}
