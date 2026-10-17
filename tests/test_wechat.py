"""Compatibility gates and local-only registrations; no real chats or model calls."""

import subprocess
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from wechat_assistant.app import create_app
from wechat_assistant.store import AppError, Store
from wechat_assistant.wechat import WeChatCheck
from test_workflows import FixtureModel, MemoryCredentials


class UnavailableWeChat:
    def __init__(self):
        self.calls = 0

    def check(self):
        self.calls += 1
        return {"status": "uia_unavailable", "message": "未暴露消息控件；读取暂停。",
                "version": "4.1.13.65", "control_count": 2, "reading_enabled": False,
                "checked_at": 1792195200}


def test_check_is_explicit_and_cannot_enable_reading(tmp_path):
    model, wechat = FixtureModel(), UnavailableWeChat()
    app = create_app(tmp_path, MemoryCredentials(), model, wechat=wechat)
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        for _ in range(2):
            state = client.get("/api/state").json()
            assert state["wechat"]["status"] == "not_checked"
        assert wechat.calls == 0
        result = client.post("/api/wechat/check", json={})
        assert result.status_code == 200
        assert result.json()["status"] == "uia_unavailable"
        assert client.get("/api/state").json()["wechat"]["reading_enabled"] is False
        assert wechat.calls == 1 and model.calls == []
        for route in ["/api/wechat/read", "/api/wechat/capture", "/api/wechat/send", "/api/send"]:
            assert client.post(route, json={}).status_code == 404
        assert client.post("/api/wechat/check", json={"read": True}).status_code == 422


def test_registrations_persist_but_never_claim_verified(tmp_path):
    path = tmp_path / "assistant.sqlite3"
    store = Store(path)
    app = create_app(tmp_path, MemoryCredentials(), FixtureModel(), store, UnavailableWeChat())
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        added = client.post("/api/wechat/bindings", json={"name": " 测试联系人 ", "kind": "contact"})
        assert added.status_code == 200 and added.json()["verified"] is False
        assert client.post("/api/wechat/bindings", json={"name": "测试联系人", "kind": "group"}).status_code == 409
        assert client.post("/api/wechat/bindings", json={"name": "测试群", "kind": "group", "verified": True}).status_code == 422
        assert client.post("/api/wechat/bindings", json={"name": "测试群", "kind": "all"}).status_code == 400
        assert client.post("/api/wechat/bindings", json={"name": "\n", "kind": "group"}).status_code == 400
        assert client.post("/api/wechat/bindings", json={"name": "群\n另一群", "kind": "group"}).status_code == 400
        reopened = Store(path)
        assert reopened.wechat_bindings()[0]["name"] == "测试联系人"
        assert reopened.wechat_bindings()[0]["verified"] is False
        assert reopened.history() == []
        assert client.delete("/api/wechat/bindings/"+added.json()["id"]).status_code == 200
        assert reopened.wechat_bindings() == []


def test_registration_limit(tmp_path):
    store = Store(tmp_path / "test.sqlite3")
    for i in range(5):
        store.add_wechat_binding(f"虚构测试群{i}", "group")
    with pytest.raises(AppError, match="最多"):
        store.add_wechat_binding("虚构测试群6", "group")
    assert len(store.wechat_bindings()) == 5


def test_probe_timeout_and_stderr_never_become_chat_data(monkeypatch):
    import wechat_assistant.wechat as module
    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(module.subprocess, "CREATE_NO_WINDOW", 0, raising=False)

    def timeout(*args, **kwargs):
        assert kwargs["timeout"] == 12
        raise subprocess.TimeoutExpired("internal-probe", 12, stderr="private-debug-data")

    monkeypatch.setattr(module.subprocess, "run", timeout)
    result = WeChatCheck().check()
    assert result["status"] == "timeout" and result["reading_enabled"] is False
    assert "private-debug-data" not in str(result)
    monkeypatch.setattr(module.subprocess, "run", lambda *a, **kw: SimpleNamespace(
        returncode=1, stdout="", stderr="private-debug-data"))
    assert WeChatCheck().check()["status"] == "check_failed"


def test_even_detected_controls_do_not_enable_reading(monkeypatch):
    import wechat_assistant.wechat as module
    monkeypatch.setattr(module.sys, "platform", "win32")
    monkeypatch.setattr(module.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(module.subprocess, "run", lambda *a, **kw: SimpleNamespace(
        returncode=0, stdout='{"status":"controls_detected","message":"需要继续核验。"}'))
    assert WeChatCheck().check()["reading_enabled"] is False
