"""On-demand scope, review gate, message identity, and expiry through real HTTP seams."""

import json
import sqlite3

import httpx
import pytest
from fastapi.testclient import TestClient

from wechat_assistant.app import create_app
from wechat_assistant.store import DAY, Store
from wechat_assistant.tracememo import TraceMemoReader, TraceMemoTrial
from test_tracememo import TEST_TOKEN, health
from test_workflows import FixtureModel, MemoryCredentials

GROUP = "虚构验证群"
GROUP_ID = "1" * 32


class TraceFixture:
    def __init__(self):
        self.requests, self.duplicate, self.empty, self.bad = [], False, False, None
        self.group_id = GROUP_ID

    def __call__(self, request):
        self.requests.append(request)
        path = request.url.path
        if path.endswith("/health"):
            return httpx.Response(200, json=health(True))
        assert request.headers["authorization"] == "Bearer " + TEST_TOKEN
        if path.endswith("/skill/tracememo-reader"):
            return httpx.Response(200, json={"version": "1.3.0"})
        if path.endswith("/contact"):
            assert dict(request.url.params) == {"filter": GROUP, "type": "group"}
            contacts = [{"type": "group", "md5": self.group_id, "m_nsNickName": GROUP}]
            if self.duplicate:
                contacts.append({**contacts[0], "md5": "2" * 32})
            return httpx.Response(200, json={"count": len(contacts), "contacts": contacts})
        assert path == "/api/v1/query/messages" and request.method == "POST"
        body = json.loads(request.content)
        assert body["scope"] == {"kind": "conversation", "conversationId": self.group_id}
        assert body["timeRange"]["endTime"] - body["timeRange"]["startTime"] == 3600
        assert body["limit"] == 20 and body["messageTypes"] == ["text"]
        assert body["excludeSystem"] is True and body["order"] == "desc"
        timestamp = (body["timeRange"]["endTime"] - 300) * 1000
        messages = [{"messageRef": f"ref-{i}", "timestamp": timestamp, "sender": "测试成员",
                     "text": "请确认需求。", "messageType": "text", "direction": "from_target"} for i in range(2)]
        if self.empty:
            messages = []
        if self.bad == "timestamp":
            messages[0]["timestamp"] -= 7200 * 1000
        if self.bad == "media":
            messages[0]["messageType"] = "image"
        if self.bad == "reference":
            messages[1]["messageRef"] = messages[0]["messageRef"]
            messages[1]["text"] = "冲突正文"
        data = {"status": "completed", "coverage": {"state": "complete"},
                "target": {"type": "group", "displayName": GROUP},
                "scope": {"kind": "conversation", "conversationCount": 1},
                "messages": messages, "returnedCount": len(messages)}
        if self.bad == "target":
            data["target"]["displayName"] = "另一个群"
        if self.bad == "partial":
            data["coverage"]["state"] = "partial"
        if self.bad == "scope":
            data["scope"]["conversationCount"] = 2
        return httpx.Response(200, json=data)


@pytest.fixture
def trial_app(tmp_path):
    credentials, model, fixture = MemoryCredentials(), FixtureModel(), TraceFixture()
    credentials.set("tracememo", TEST_TOKEN)
    app = create_app(tmp_path, credentials, model, tracememo=TraceMemoReader(httpx.MockTransport(fixture)))
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        yield client, app.state.store, model, fixture, credentials


def lookup(client):
    result = client.post("/api/tracememo/group", json={"name": GROUP})
    assert result.status_code == 200
    return result.json()["ticket"]


def preview(client, ticket=None):
    return client.post("/api/tracememo/preview", json={"ticket": ticket or lookup(client), "trial_confirmed": True})


def test_preview_requires_explicit_selection_then_review_before_model(trial_app):
    client, store, model, fixture, _ = trial_app
    client.get("/api/state");client.get("/api/state")
    assert fixture.requests == []
    ticket = lookup(client)
    assert not any(r.url.path.endswith("/query/messages") for r in fixture.requests)
    assert client.post("/api/tracememo/preview", json={"ticket": ticket, "trial_confirmed": False}).status_code == 409
    assert client.post("/api/tracememo/preview", json={"ticket": ticket, "trial_confirmed": "true"}).status_code == 422
    result = preview(client, ticket)
    assert result.status_code == 200
    data = result.json()
    assert data["count"] == 2 and data["new_count"] == 2
    source = data["source"]
    assert len(source["origin"]["messages"]) == 2 and source["body"].count("请确认需求。") == 2
    assert model.calls == []
    assert preview(client, ticket).status_code == 409
    generate = {"kind": "summary", "provider": "deepseek", "title": source["title"],
                "text": source["body"], "source_id": source["id"]}
    assert client.post("/api/generate", json=generate).status_code == 409
    assert model.calls == []
    omitted_id = {k: v for k, v in generate.items() if k != "source_id"}
    assert client.post("/api/generate", json={**omitted_id, "reviewed": True}).status_code == 409
    assert client.post("/api/generate", json={**omitted_id, "reviewed": True, "title": "改名导入"}).status_code == 409
    assert model.calls == [] and len(store.history()) == 1
    assert client.post("/api/generate", json={**generate, "reviewed": True, "text": "更改正文"}).status_code == 409
    result = client.post("/api/generate", json={**generate, "reviewed": True})
    assert result.status_code == 200 and result.json()["source_id"] == source["id"]
    assert "小号试验" in result.json()["payload"]["scope"]
    assert len(model.calls) == 1
    assert len(store.history()) == 1


def test_duplicate_names_and_token_changes_stop_before_read(trial_app):
    client, _, model, fixture, _ = trial_app
    fixture.duplicate = True
    assert client.post("/api/tracememo/group", json={"name": GROUP}).status_code == 409
    fixture.duplicate = False
    ticket = lookup(client)
    fixture.group_id = "2" * 32
    assert preview(client, ticket).status_code == 409
    fixture.group_id = GROUP_ID
    ticket = lookup(client)
    assert client.post("/api/tracememo/token", json={"key": "b" * 43}).status_code == 200
    assert preview(client, ticket).status_code == 409
    assert not any(r.url.path.endswith("/query/messages") for r in fixture.requests)
    assert model.calls == []


@pytest.mark.parametrize("bad", ["timestamp", "media", "reference", "target", "partial", "scope"])
def test_invalid_results_never_saved_or_sent_to_model(trial_app, bad):
    client, store, model, fixture, _ = trial_app
    fixture.bad = bad
    result = preview(client)
    assert result.status_code == 502
    assert store.history() == [] and model.calls == []
    assert "冲突正文" not in result.text


def test_empty_window_does_not_expand_or_call_model(trial_app):
    client, store, model, fixture, _ = trial_app
    fixture.empty = True
    result = preview(client)
    assert result.status_code == 200 and result.json()["source"] is None
    assert store.history() == [] and model.calls == []
    assert sum(r.url.path.endswith("/query/messages") for r in fixture.requests) == 1


def test_selection_expiry(tmp_path):
    now = [1792300000.0]
    fixture = TraceFixture()
    trial = TraceMemoTrial(TraceMemoReader(httpx.MockTransport(fixture)), Store(tmp_path / "test.db"), lambda: now[0])
    selection = trial.lookup(TEST_TOKEN, GROUP)
    now[0] += 301
    from wechat_assistant.store import AppError
    with pytest.raises(AppError, match="过期"):
        trial.preview(TEST_TOKEN, selection["ticket"], True)
    assert not any(r.url.path.endswith("/query/messages") for r in fixture.requests)


def test_overlapping_messages_keep_first_seen_expiry_and_cascade(tmp_path):
    now = [1792300000.0]
    store = Store(tmp_path / "retention.db", lambda: now[0])
    first_message = {"ref": "message-A", "timestamp": int(now[0] * 1000), "sender": "成员",
                     "text": "重复内容", "direction": "from_target"}
    batch = {"messages": [first_message], "start": now[0] - 3600, "end": now[0], "at_limit": False}
    first = store.trace_preview("test-scope", GROUP, batch)
    first_expiry = first["source"]["expires"]
    store.save_result(first["source"]["id"], "summary", {"items": []}, "fixture")
    now[0] += 60
    again = store.trace_preview("test-scope", GROUP, batch)
    assert again["source"]["id"] == first["source"]["id"]
    assert again["known_count"] == 1 and again["new_count"] == 0
    assert again["source"]["expires"] == first_expiry
    second_message = {**first_message, "ref": "message-B"}
    overlap = store.trace_preview("test-scope", GROUP, {**batch, "messages": [first_message, second_message]})
    assert overlap["count"] == 2 and overlap["new_count"] == 1 and overlap["known_count"] == 1
    assert overlap["source"]["body"].count("重复内容") == 2
    assert overlap["source"]["expires"] == first_expiry
    now[0] = first_expiry + 1
    store.cleanup()
    assert store.history() == []
    with store.db() as db:
        assert db.execute("SELECT COUNT(*) FROM trace_sources").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 0


def test_expired_snapshot_cannot_generate(trial_app):
    client, store, model, _, _ = trial_app
    source = preview(client).json()["source"]
    with store.db() as db:
        db.execute("UPDATE sources SET expires=0 WHERE id=?", (source["id"],))
    result = client.post("/api/generate", json={"kind": "summary", "provider": "deepseek", "title": GROUP,
                         "text": source["body"], "source_id": source["id"], "reviewed": True})
    assert result.status_code == 404 and model.calls == []


def test_conflicting_reference_across_reads_rolls_back_entire_batch(tmp_path):
    from wechat_assistant.store import AppError
    store = Store(tmp_path / "conflict.db")
    message = {"ref": "stable-reference", "timestamp": 1792300000000, "sender": "成员",
               "text": "最初正文", "direction": "from_target"}
    batch = {"messages": [message], "start": 1792296400, "end": 1792300000, "at_limit": False}
    first = store.trace_preview("scope", GROUP, batch)
    with pytest.raises(AppError, match="不一致"):
        store.trace_preview("scope", GROUP, {**batch, "messages": [
            {**message, "ref": "new-reference"}, {**message, "text": "冲突正文"}]})
    assert store.get_source(first["source"]["id"])["body"].endswith("最初正文")
    assert len(store.history()) == 1
    with store.db() as db:
        assert db.execute("SELECT COUNT(*) FROM trace_receipts").fetchone()[0] == 1


def test_early_receipt_migrates_from_saved_line_without_expiry_extension(tmp_path):
    from wechat_assistant.store import AppError
    path = tmp_path / "early.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE trace_receipts (identity TEXT PRIMARY KEY, first_seen REAL NOT NULL, expires REAL NOT NULL)")
    store = Store(path)
    message = {"ref": "early-ref", "timestamp": 1792300000000, "sender": "成员",
               "text": "已保存正文\n第二行", "direction": "from_target"}
    batch = {"messages": [message], "start": 1792296400, "end": 1792300000, "at_limit": False}
    first = store.trace_preview("scope", GROUP, batch)
    legacy_origin = store.get_source(first["source"]["id"])["origin"]
    legacy_origin.pop("scope_digest")
    with store.db() as db:
        db.execute("UPDATE trace_receipts SET digest=NULL")
        db.execute("UPDATE trace_sources SET origin=?", (json.dumps(legacy_origin),))
    reopened = Store(store.path)
    same = reopened.trace_preview("scope", GROUP, batch)
    assert same["known_count"] == 1 and same["source"]["expires"] == first["source"]["expires"]
    with reopened.db() as db:
        db.execute("UPDATE trace_receipts SET digest=NULL")
    with pytest.raises(AppError, match="不一致"):
        reopened.trace_preview("scope", GROUP, {**batch, "messages": [{**message, "text": "篡改正文"}]})


def test_unscoped_legacy_source_cannot_prove_another_scopes_receipt(tmp_path):
    from wechat_assistant.store import AppError
    store = Store(tmp_path / "scopes.db")
    message = {"ref": "same-reference", "timestamp": 1792300000000, "sender": "成员",
               "text": "A 的正文", "direction": "from_target"}
    batch = {"messages": [message], "start": 1792296400, "end": 1792300000, "at_limit": False}
    first = store.trace_preview("scope-A", GROUP, batch)
    other = store.trace_preview("scope-B", GROUP, {**batch, "messages": [{**message, "text": "B 的正文"}]})
    with store.db() as db:
        for source in [first["source"], other["source"]]:
            origin = source["origin"].copy()
            origin.pop("scope_digest")
            db.execute("UPDATE trace_sources SET origin=? WHERE source_id=?", (json.dumps(origin), source["id"]))
        db.execute("UPDATE trace_receipts SET digest=NULL")
    store.delete_source(first["source"]["id"])
    with pytest.raises(AppError, match="不一致"):
        store.trace_preview("scope-A", GROUP, {**batch, "messages": [{**message, "text": "B 的正文"}]})
    assert len(store.history()) == 1
