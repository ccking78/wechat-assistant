import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from wechat_assistant.app import create_app
from wechat_assistant.engine import Engine, checked_summary
from wechat_assistant.store import AppError, DAY, Store


class MemoryCredentials:
    def __init__(self):
        self.keys = {"aliyun": "private-test-key", "deepseek": "private-test-key-2"}

    def get(self, provider):
        return self.keys.get(provider)

    def set(self, provider, value):
        self.keys[provider] = value


class FixtureModel:
    """Deterministic provider substitute used only by tests."""
    def __init__(self):
        self.calls = []
        self.error = False
        self.bad_reference = False

    def ready(self):
        return True

    def call(self, provider, key, messages):
        self.calls.append((provider, messages))
        if self.error:
            raise TimeoutError("private-test-key secret transport details")
        task = json.loads(messages[-1]["content"])
        if task["operation"] == "summary":
            quote = "不存在的引文" if self.bad_reference else task["lines"][0]["text"]
            data = {"items": [{"category": "todo", "text": "确认活动需求", "sources": [{"line": 1, "quote": quote}]}]}
        elif task["operation"] == "voice":
            data = {"proposed_rules": "语气简洁，先确认信息，少用感叹号。"}
        else:
            data = {"message": "收到，我先确认一下需求。", "questions": ["完成时间尚未确认。"]}
        return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(data, ensure_ascii=False)}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 40}}


@pytest.fixture
def setup(tmp_path):
    store = Store(tmp_path / "app.sqlite3")
    credentials = MemoryCredentials()
    model = FixtureModel()
    app = create_app(tmp_path, credentials, model, store)
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        yield client, store, model, credentials


def payload(**kwargs):
    return {"kind": "summary", "provider": "aliyun", "title": "测试", "text": "小林：请确认活动需求。", **kwargs}


def test_summary_draft_edit_and_restart(setup):
    client, store, model, _ = setup
    result = client.post("/api/generate", json=payload()).json()
    assert result["payload"]["items"][0]["sources"][0]["quote"] == "小林：请确认活动需求。"
    draft = client.post("/api/generate", json=payload(kind="draft", intent="先确认需求")).json()
    assert draft["source_id"] == result["source_id"]
    response = client.post("/api/drafts", json={"source_id": result["source_id"], "text": "收到，我看过再答复你。"})
    assert response.status_code == 200
    reopened = Store(store.path)
    assert reopened.details(result["source_id"])["results"][-1]["payload"]["message"] == "收到，我看过再答复你。"
    assert len(reopened.history()) == 1


def test_provider_switch_and_voice_needs_confirmation(setup):
    client, store, model, _ = setup
    client.post("/api/generate", json=payload(kind="voice", text="收到，核对后再说。"))
    assert store.voice()["id"] == 0
    client.post("/api/voice", json={"rules": "简短，不用感叹号"})
    client.post("/api/generate", json=payload(kind="draft", provider="deepseek", intent="先确认"))
    assert model.calls[-1][0] == "deepseek"
    task = json.loads(model.calls[-1][1][-1]["content"])
    assert task["confirmed_voice_rules"] == "简短，不用感叹号"
    assert {p["provider"] for p in store.usage()["providers"]} == {"aliyun", "deepseek"}


def test_fabricated_quote_rejected_but_usage_kept(setup):
    client, store, model, _ = setup
    model.bad_reference = True
    response = client.post("/api/generate", json=payload())
    assert response.status_code == 502
    assert store.usage()["total"] > 0
    assert store.details(store.history()[0]["id"])["results"] == []


def test_timeout_no_retry_and_conservative_charge(setup):
    client, store, model, _ = setup
    model.error = True
    response = client.post("/api/generate", json=payload())
    assert response.status_code == 502
    assert "private-test-key" not in response.text
    assert len(model.calls) == 1
    assert store.usage()["total"] > 0
    with store.db() as db:
        assert db.execute("SELECT status FROM usage").fetchone()[0] == "uncertain"


def test_budget_blocks_network_before_call(setup):
    client, _, model, _ = setup
    client.post("/api/budget", json={"amount": .01})
    response = client.post("/api/generate", json=payload(provider="deepseek", text="测试" * 6000))
    assert response.status_code == 409
    assert model.calls == []


def test_credentials_never_returned_or_serialized(setup):
    client, store, _, credentials = setup
    response = client.post("/api/providers/aliyun/key", json={"key": "new-secret-123"})
    assert response.status_code == 200
    assert credentials.get("aliyun") == "new-secret-123"
    assert "new-secret" not in client.get("/api/state").text
    bad = client.post("/api/providers/aliyun/key", json={"key": 123, "unexpected": "secret"})
    assert bad.status_code == 422 and "secret" not in bad.text
    assert b"new-secret" not in store.path.read_bytes()


def test_cross_origin_and_missing_token_blocked(setup):
    client, _, model, _ = setup
    assert client.post("/api/generate", json=payload(), headers={"Origin": "https://evil.invalid"}).status_code == 403
    assert client.get("/api/state", headers={"X-App-Token": "wrong"}).status_code == 403
    assert client.get("/api/state", headers={"Host": "evil.invalid"}).status_code == 400
    assert model.calls == []


def test_delete_removes_derivatives_not_usage(setup):
    client, store, _, _ = setup
    result = client.post("/api/generate", json=payload()).json()
    assert client.delete("/api/sources/" + result["source_id"]).status_code == 200
    assert client.get("/api/sources/" + result["source_id"]).status_code == 404
    with store.db() as db:
        assert db.execute("SELECT count(*) FROM results").fetchone()[0] == 0
    assert store.usage()["total"] > 0


def test_original_line_numbers_with_blank_lines(setup):
    client, _, _, _ = setup
    # The first fixture citation deliberately uses a blank line and must be rejected.
    response = client.post("/api/generate", json=payload(text="\n小林：请确认活动需求。\n"))
    assert response.status_code == 502


def test_duplicate_lines_not_deduplicated_and_expiry_not_extended(tmp_path):
    now = [1000000.0]
    store = Store(tmp_path / "test.sqlite3", clock=lambda: now[0])
    source = store.source("群", "收到\n收到")
    now[0] += 5 * DAY
    repeated = store.source("群", "收到\n收到")
    assert repeated["expires"] == source["expires"]
    assert repeated["body"].splitlines() == ["收到", "收到"]
    store.save_result(source["id"], "draft", {"message": "收到"}, "test")
    store.save_voice("少用感叹号")
    now[0] = source["expires"] + 1
    store.cleanup()
    assert not store.history()
    assert store.voice()["rules"] == "少用感叹号"
    with store.db() as db:
        assert db.execute("SELECT count(*) FROM results").fetchone()[0] == 0


def test_budget_reservation_survives_restart_and_is_atomic(tmp_path):
    path = tmp_path / "budget.sqlite3"
    store = Store(path)
    store.set_setting("budget", .01)
    def reserve():
        try:
            return Store(path).reserve("aliyun", "summary", 6000)
        except AppError:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: reserve(), range(2)))
    assert sum(bool(r) for r in results) == 1
    assert Store(path).usage()["total"] == .006


def test_strict_result_shape_and_source_validation():
    with pytest.raises(AppError):
        checked_summary({"items": [{"category": "todo", "text": "事项", "sources": [{"line": True, "quote": "消息"}]}]}, ["消息"])


def test_summary_split_request_never_looks_like_empty_summary():
    with pytest.raises(AppError, match="分段"):
        checked_summary({"items": [], "needs_split": True}, ["事项"])


def test_no_sending_route(setup):
    client, _, _, _ = setup
    assert client.post("/api/send", json={}).status_code == 404
