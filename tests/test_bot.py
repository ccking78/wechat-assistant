"""No live channel: test policy, billing, isolation and at-most-once submission."""

import json
import threading
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from wechat_assistant.app import create_app
from wechat_assistant.bot import BotStore, GroupBot, GroupEvent, Session
from wechat_assistant.engine import MeteredModel
from wechat_assistant.store import AppError, DAY, Store
from test_workflows import FixtureModel, MemoryCredentials


@pytest.fixture
def fixture(tmp_path):
    now = [1_790_000_000.0]
    clock = lambda: now[0]
    personal = Store(tmp_path / "personal.sqlite3", clock)
    personal.source("私人测试", "PRIVATE_MESSAGE_DO_NOT_USE")
    personal.save_voice("PRIVATE_VOICE_DO_NOT_USE")
    model = FixtureModel()
    store = BotStore(tmp_path / "bot.sqlite3", clock)
    bot = GroupBot(store, MeteredModel(personal, MemoryCredentials(), model), clock)
    sends = []
    bot.bind_session(Session("bot-account", "allowed-room", True), lambda *args: sends.append(args))
    bot.enable()
    event = GroupEvent("bot-account", "allowed-room", "member", "message-1", clock(),
                       "推荐一个室内小游戏", ("bot-account",), "native_ids")
    return bot, event, model, sends, now, personal


@pytest.mark.parametrize("change,reason", [
    ({"account_id": "other-account"}, "account_mismatch"),
    ({"room_id": "other-room"}, "other_group"),
    ({"is_direct": True}, "direct_message"),
    ({"is_self": True}, "self_message"),
    ({"sender_id": "bot-account"}, "self_message"),
    ({"native_mentions": ()}, "not_mentioned"),
    ({"native_mentions": ("other-user",)}, "not_mentioned"),
    ({"mention_evidence": "inferred"}, "mention_unverified"),
    ({"mention_evidence": "unknown"}, "mention_unverified"),
    ({"native_mentions": ("bot-account", "announcement@all")}, "mention_all"),
    ({"kind": "image"}, "unsupported_type"),
    ({"text": " "}, "invalid_text"),
    ({"text": "长" * 2001}, "invalid_text"),
    ({"message_id": ""}, "missing_identity"),
    ({"sender_id": ""}, "missing_identity"),
    ({"timestamp": 1_790_000_000 - 121}, "stale_message"),
    ({"timestamp": 1_790_000_000 + 6}, "stale_message"),
])
def test_rejected_events_never_store_call_or_send(fixture, change, reason):
    bot, event, model, sends, _, personal = fixture
    assert bot.handle(replace(event, **change)) == {"status": "ignored", "reason": reason}
    assert bot.store.counts() == {}
    assert model.calls == sends == []
    assert personal.usage()["total"] == 0


def test_success_duplicate_conflict_and_personal_context_isolation(fixture):
    bot, event, model, sends, _, personal = fixture
    assert bot.handle(event)["status"] == "submitted"
    assert bot.handle(event)["reason"] == "duplicate"
    assert bot.handle(replace(event, text="different"))["reason"] == "identity_conflict"
    assert len(model.calls) == len(sends) == 1
    assert sends[0][:2] == ("bot-account", "allowed-room")
    messages = model.calls[0][1]
    assert "PRIVATE_" not in json.dumps(messages)
    assert json.loads(messages[-1]["content"])["recent_qa"] == []
    assert personal.usage()["total"] > 0
    assert len(personal.history()) == 1  # bot questions never enter personal sources


def test_context_is_per_member_bounded_and_expires_from_first_source(fixture):
    bot, event, model, _, now, _ = fixture
    for i in range(5):
        now[0] += 11
        assert bot.handle(replace(event, message_id=str(i), timestamp=now[0]))["status"] == "submitted"
    task = json.loads(model.calls[-1][1][-1]["content"])
    assert len(task["recent_qa"]) == 3
    with bot.store.db() as db:
        rows = db.execute("SELECT expires FROM events").fetchall()
        assert len({r[0] for r in rows}) == 1  # descendants inherit earliest content expiry
    now[0] += 11
    bot.handle(replace(event, sender_id="other-member", message_id="other", timestamp=now[0]))
    assert json.loads(model.calls[-1][1][-1]["content"])["recent_qa"] == []
    now[0] += 901
    bot.handle(replace(event, message_id="later", timestamp=now[0]))
    assert json.loads(model.calls[-1][1][-1]["content"])["recent_qa"] == []
    now[0] += 30 * DAY
    assert bot.store.counts() == {}


def test_budget_blocks_send_and_unknown_send_never_retries(fixture):
    bot, event, model, sends, now, personal = fixture
    personal.set_setting("budget", .001)
    assert bot.handle(event)["status"] == "failed"
    assert model.calls == sends == []
    personal.set_setting("budget", 20)

    def unknown(*args):
        sends.append(args)
        raise TimeoutError("channel secret MUST_NOT_LEAK")

    bot.bind_session(bot.session, unknown)
    bot.enable()
    now[0] += 11
    event = replace(event, message_id="send-unknown", timestamp=now[0])
    assert bot.handle(event) == {"status": "uncertain"}
    assert not bot.enabled
    bot.enable()
    assert bot.handle(event)["reason"] == "duplicate"
    assert len(sends) == 1
    reopened = BotStore(bot.store.path, bot.clock)
    restarted = GroupBot(reopened, bot.model, bot.clock)
    assert not restarted.enabled
    restarted.bind_session(bot.session, unknown)
    restarted.enable()
    assert restarted.handle(event)["reason"] == "duplicate"


def test_stop_or_rebind_during_generation_prevents_submission(fixture):
    bot, event, model, sends, _, _ = fixture
    entered, release = threading.Event(), threading.Event()
    original = model.call

    def blocking(*args):
        entered.set()
        assert release.wait(5)
        return original(*args)

    model.call = blocking
    results = []
    thread = threading.Thread(target=lambda: results.append(bot.handle(event)))
    thread.start()
    assert entered.wait(5)
    # A distinct event cannot queue behind the in-flight model call.
    assert bot.handle(replace(event, sender_id="another", message_id="busy"))["reason"] == "busy"
    bot.stop()
    bot.enable()  # even re-enabling cannot revive the old epoch
    release.set()
    thread.join(5)
    assert not thread.is_alive()
    assert results == [{"status": "cancelled"}]
    assert sends == []


def test_rate_limit_and_restart_interrupted_claim(fixture):
    bot, event, model, sends, now, _ = fixture
    assert bot.handle(event)["status"] == "submitted"
    assert bot.handle(replace(event, message_id="too-soon"))["reason"] == "rate_limited"
    now[0] += 11
    interrupted = replace(event, message_id="interrupted", timestamp=now[0])
    assert bot.store.claim(interrupted)[1] is None
    reopened = BotStore(bot.store.path, bot.clock)
    assert reopened.counts()["uncertain"] == 1
    assert reopened.claim(interrupted)[1] == "duplicate"
    bot.bind_session(Session("bot-account", "allowed-room", False), sends.append)
    with pytest.raises(AppError):
        bot.enable()


def test_preview_api_cannot_bind_enable_or_inject_real_events(tmp_path):
    model, credentials = FixtureModel(), MemoryCredentials()
    app = create_app(tmp_path, credentials, model)
    with TestClient(app) as client:
        assert client.get("/api/bot").status_code == 403
        client.headers["X-App-Token"] = app.state.token
        assert client.post("/api/bot/config", json={"group_name": "虚构测试群", "provider": "deepseek"}).status_code == 200
        for scenario in ["unmentioned", "literal", "other_group", "direct", "self", "at_all"]:
            result = client.post("/api/bot/preview", json={"text": "虚构问题", "scenario": scenario}).json()
            assert result["sent"] is result["model_called"] is False
        assert model.calls == []
        result = client.post("/api/bot/preview", json={"text": "虚构问题", "scenario": "mentioned"}).json()
        assert result["status"] == "preview" and not result["sent"]
        assert len(model.calls) == 1
        assert app.state.bot.store.counts() == {}
        assert not client.get("/api/bot").json()["enabled"]
        for endpoint in ["enable", "events", "bind", "send"]:
            assert client.post("/api/bot/" + endpoint, json={}).status_code == 404
        assert client.post("/api/bot/preview", json={"text": "test", "scenario": "mentioned", "room_id": "real"}).status_code == 422
        assert client.post("/api/bot/preview", headers={"Origin": "https://evil.example"}, json={"text": "test", "scenario": "mentioned"}).status_code == 403
        assert client.post("/api/bot/preview", json={"text": "test", "scenario": "invented"}).status_code == 400
        assert client.post("/api/bot/stop", json={}).json() == {"enabled": False}


def test_model_failure_does_not_send_or_leak_secret(fixture):
    bot, event, model, sends, _, _ = fixture
    model.error = True
    result = bot.handle(event)
    assert result["status"] == "failed"
    assert "secret" not in json.dumps(result)
    assert sends == []
    assert bot.handle(event)["reason"] == "duplicate"


@pytest.mark.parametrize("mentions,evidence", [((), "unknown"), ((), "inferred"),
    (("bot-account",), "native_ids"), (("announcement@all",), "unknown")])
def test_all_text_mode_replies_without_mention_requirement(fixture, mentions, evidence):
    bot, event, model, sends, _, _ = fixture
    bot.store.configure("虚构测试群", "deepseek", "all_text")
    event = replace(event, native_mentions=mentions, mention_evidence=evidence)
    assert bot.handle(event)["status"] == "submitted"
    assert len(sends) == len(model.calls) == 1


@pytest.mark.parametrize("changes", [{"is_direct": True}, {"room_id": "other"},
    {"account_id": "other"}, {"is_self": True}, {"kind": "system"}, {"kind": "image"}])
def test_all_text_keeps_scope_self_and_type_restrictions(fixture, changes):
    bot, event, model, sends, _, _ = fixture
    bot.store.configure("虚构测试群", "deepseek", "all_text")
    assert bot.handle(replace(event, **changes))["status"] == "ignored"
    assert model.calls == sends == []


def test_all_text_api_and_old_config_does_not_silently_widen(tmp_path):
    model = FixtureModel()
    app = create_app(tmp_path, MemoryCredentials(), model)
    with TestClient(app) as client:
        client.headers["X-App-Token"] = app.state.token
        assert client.get("/api/bot").json()["trigger"] == "mentions"
        data = {"group_name": "虚构测试群", "provider": "deepseek", "trigger": "all_text"}
        assert client.post("/api/bot/config", json=data).status_code == 200
        response = client.post("/api/bot/preview", json={"text": "普通文字", "scenario": "unmentioned"})
        assert response.json()["status"] == "preview" and not response.json()["sent"]
        assert client.post("/api/bot/config", json={**data, "trigger": "typo"}).status_code == 400
        assert client.post("/api/bot/channel/enable", json={"session": "guessed"}).status_code == 409


def test_messages_before_activation_never_replay(fixture):
    bot, event, model, sends, now, _ = fixture
    now[0] += 2
    bot.stop()
    bot.enable()
    assert bot.handle(event)["reason"] == "before_activation"
    assert model.calls == sends == []
