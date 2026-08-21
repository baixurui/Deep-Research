from __future__ import annotations

import httpx
import pytest

from app.llm.bailian_client import BailianClient, BailianConfigurationError, BailianResponseError


def test_client_rejects_missing_api_key():
    with pytest.raises(BailianConfigurationError, match="BAILIAN_API_KEY"):
        BailianClient(api_key="", base_url="https://dashscope.aliyuncs.com/compatible-mode/v1")


def test_client_rejects_non_json_model_output():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "not-json"}}]})

    client = BailianClient(
        api_key="test-key",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(BailianResponseError, match="JSON"):
        client.chat_completion(model="deepseek-v4-pro", messages=[])


def test_client_wraps_http_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "bad gateway"})

    client = BailianClient(
        api_key="test-key",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(BailianResponseError, match="request failed"):
        client.chat_completion(model="deepseek-v4-pro", messages=[])
