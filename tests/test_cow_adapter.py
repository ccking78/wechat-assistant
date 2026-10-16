"""Exercise the installed CowAgent HTTP layer without paid network traffic."""
import json
import os
from pathlib import Path

import pytest
import requests

from wechat_assistant.engine import CowClient
from wechat_assistant.settings import WORK


def test_cow_adapter_real_client_two_providers(tmp_path, monkeypatch):
    source = Path(os.environ.get("COWAGENT_SOURCE", str(WORK / "vendor/CowAgent")))
    if not source.exists():
        pytest.skip("CowAgent is not installed in this environment")
    monkeypatch.setenv("COWAGENT_SOURCE", str(source))
    calls = []
    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}],
                                        "usage": {"prompt_tokens": 4, "completion_tokens": 2}}).encode()
        return response
    monkeypatch.setattr(requests, "post", fake_post)
    client = CowClient(tmp_path)
    assert client.ready()
    for provider in ["aliyun", "deepseek"]:
        response = client.call(provider, "test-only-key", [{"role": "user", "content": "JSON {}"}])
        assert response["usage"]["prompt_tokens"] == 4
    assert "dashscope.aliyuncs.com" in calls[0][0]
    assert "api.deepseek.com" in calls[1][0]
    for _, kwargs in calls:
        assert not kwargs["json"].get("tools")
        assert kwargs["json"]["response_format"] == {"type": "json_object"}
        assert kwargs["json"]["max_tokens"] == 2048
    assert not list(tmp_path.rglob("*.db"))
    assert not list(tmp_path.rglob("MEMORY.md"))
