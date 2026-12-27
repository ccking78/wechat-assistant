import json
import sqlite3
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
        else:
            raise AssertionError("Only summaries may reach the model")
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


def test_summary_and_restart(setup):
    client, store, model, _ = setup
    result = client.post("/api/generate", json=payload()).json()
    assert result["payload"]["items"][0]["sources"][0]["quote"] == "小林：请确认活动需求。"
    reopened = Store(store.path)
    assert reopened.details(result["source_id"])["results"][-1]["payload"] == result["payload"]
    assert len(reopened.history()) == 1


def test_provider_switch_and_no_legacy_voice_context(setup):
    client, store, model, _ = setup
    with store.db() as db:
        db.execute("INSERT INTO voice_versions(rules,created) VALUES (?,?)", ("PRIVATE_LEGACY_VOICE", store.clock()))
    client.post("/api/generate", json=payload())
    client.post("/api/generate", json=payload(provider="deepseek"))
    assert model.calls[-1][0] == "deepseek"
    task = json.loads(model.calls[-1][1][-1]["content"])
    assert set(task) == {"operation", "lines"}
    assert "PRIVATE_LEGACY_VOICE" not in json.dumps(model.calls)
    assert "voice" not in client.get("/api/state").json()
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
    store.save_result(source["id"], "summary", {"items": []}, "test")
    now[0] = source["expires"] + 1
    store.cleanup()
    assert not store.history()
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


def test_removed_robot_and_reply_routes_cannot_call_model_or_create_bot_storage(setup):
    client, store, model, _ = setup
    for route in ["/api/bot", "/api/bot/config", "/api/bot/preview", "/api/bot/stop",
                  "/api/bot/channel/connect", "/api/bot/channel/confirm", "/api/bot/channel/enable",
                  "/api/bot/channel/disconnect", "/api/voice", "/api/drafts"]:
        assert client.post(route, json={}).status_code == 404
    assert client.get("/api/bot").status_code == 404
    for kind in ["draft", "voice", "robot"]:
        assert client.post("/api/generate", json=payload(kind=kind)).status_code == 400
        with pytest.raises(AppError):
            Engine(store, MemoryCredentials(), model).run(kind, "deepseek", {"body": "synthetic"})
    assert not (store.path.parent / "bot").exists()
    assert store.history() == [] and model.calls == []


def test_legacy_drafts_remain_on_disk_but_summary_api_only_exposes_summaries(setup):
    client, store, _, _ = setup
    source = store.source("旧群", "合成历史原文")
    store.save_result(source["id"], "draft", {"message": "PRIVATE_LEGACY_DRAFT"}, "test")
    assert store.history() == []
    assert client.get("/api/sources/" + source["id"]).json()["results"] == []
    store.save_result(source["id"], "summary", {"items": []}, "test")
    data = client.get("/api/sources/" + source["id"]).json()
    assert [item["kind"] for item in data["results"]] == ["summary"]
    with store.db() as db:
        assert db.execute("SELECT count(*) FROM results WHERE kind='draft'").fetchone()[0] == 1


def test_existing_bot_content_still_expires_without_restoring_bot(tmp_path):
    now = [1000000.0]
    store = Store(tmp_path / "assistant.sqlite3", clock=lambda: now[0])
    legacy = tmp_path / "bot" / "bot.sqlite3"
    legacy.parent.mkdir()
    with sqlite3.connect(legacy) as db:
        db.execute("CREATE TABLE events (id TEXT, question TEXT, answer TEXT, expires REAL)")
        db.executemany("INSERT INTO events VALUES (?,?,?,?)", [
            ("expired", "EXPIRED_OLD_Q_UNIQUE", "EXPIRED_OLD_A_UNIQUE", now[0] - 1),
            ("later", "UNEXPIRED_PRIVATE_QUESTION", "UNEXPIRED_PRIVATE_ANSWER", now[0] + DAY)])
    app = create_app(tmp_path, MemoryCredentials(), FixtureModel(), store)
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        with sqlite3.connect(legacy) as db:
            assert db.execute("SELECT id FROM events").fetchall() == [("later",)]
        assert b"EXPIRED_OLD_Q_UNIQUE" not in legacy.read_bytes()
        now[0] += DAY + 1
        assert client.post("/api/cleanup", json={}).json()["legacy_deleted"] == 1
        with sqlite3.connect(legacy) as db:
            assert db.execute("SELECT count(*) FROM events").fetchone()[0] == 0
        assert client.post("/api/bot/channel/connect", json={}).status_code == 404
