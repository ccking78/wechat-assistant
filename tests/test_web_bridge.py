"""Use a real private pipe and synthetic worker, no network or WeChat login."""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from wechat_assistant.bot import BotStore, GroupBot
from wechat_assistant.engine import MeteredModel
from wechat_assistant.store import AppError, Store
from wechat_assistant.web_bridge import WebBridge
from test_workflows import FixtureModel, MemoryCredentials


def until(predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        time.sleep(.02)
    assert predicate()


@pytest.fixture
def bridge(tmp_path, monkeypatch):
    model = FixtureModel()
    bot = GroupBot(BotStore(tmp_path / "bot.sqlite3"), MeteredModel(Store(tmp_path / "personal.sqlite3"), MemoryCredentials(), model))
    bot.configure("虚构测试群", "deepseek", "all_text")
    channel = WebBridge(bot, tmp_path, node=sys.executable)
    (channel.root / "node_modules/wechaty").mkdir(parents=True)
    (channel.root / "node_modules/wechaty/package.json").write_text("{}")
    popen = subprocess.Popen

    def launch(args, **kwargs):
        kwargs["env"] = {**kwargs["env"], "PYTHONIOENCODING": "utf-8"}
        return popen([sys.executable, str(Path(__file__).with_name("bridge_fixture.py"))], **kwargs)

    monkeypatch.setattr("wechat_assistant.web_bridge.subprocess.Popen", launch)
    try:
        yield channel, bot, model
    finally:
        channel.disconnect()


def test_pipe_login_bind_enable_unmentioned_send_and_pause(bridge):
    channel, bot, model = bridge
    assert channel.installed()
    channel.connect()
    until(lambda: channel.state()["ready"])
    assert not bot.enabled
    with pytest.raises(AppError):
        channel.confirm("stale-session")
    with pytest.raises(AppError):
        channel.enable("session-1")
    channel.confirm("session-1")
    assert channel.state()["confirmed"] and not bot.enabled
    channel.enable("session-1")
    channel._rpc("fixture_emit", message="new")
    until(lambda: bot.store.counts().get("submitted") == 1)
    assert len(model.calls) == 1
    channel._rpc("fixture_emit", message="wrong-room", room="other-room")
    channel._rpc("fixture_emit", message="wrong-session", session="other-session")
    channel.pause()
    assert not channel.state()["enabled"] and not bot.enabled
    channel._rpc("fixture_emit", message="paused")
    assert len(model.calls) == 1
    channel.disconnect()
    assert not channel.state()["ready"]
    assert channel.state()["session"] == ""


def test_logout_invalidates_binding_and_qr_never_persists(bridge):
    channel, bot, model = bridge
    channel.connect()
    until(lambda: channel.state()["ready"])
    channel.confirm("session-1")
    channel.enable("session-1")
    channel._rpc("fixture_logout")
    until(lambda: not bot.enabled)
    assert channel.state()["account_id"] == ""
    assert not channel.state()["confirmed"]
    with pytest.raises(AppError):
        channel.enable("session-1")
    channel._event({"event": "scan", "qr": "synthetic-local-qr", "status": 2})
    image = channel.state()["qr_image"]
    assert image.startswith("data:image/svg+xml;base64,")
    assert not list(channel.root.glob("*.memory-card.json"))
    assert model.calls == []


def test_free_channel_rejects_mention_policy_and_config_legacy(bridge):
    channel, bot, model = bridge
    channel.connect()
    until(lambda: channel.state()["ready"])
    bot.store.configure("虚构测试群", "deepseek", "mentions")
    with pytest.raises(AppError):
        channel.confirm("session-1")
    assert not bot.enabled and model.calls == []
    with bot.store.db() as db:
        db.execute("UPDATE settings SET value=? WHERE key='config'", (json.dumps({"group_name":"旧设置","provider":"deepseek"}),))
    assert bot.store.config()["trigger"] == "mentions"


def test_offline_heartbeat_invalidates_identity_and_stops_replies(bridge):
    channel, bot, model = bridge
    channel.connect()
    until(lambda: channel.state()["ready"])
    channel.confirm("session-1")
    channel.enable("session-1")
    channel._event({"event": "heartbeat", "online": False})
    until(lambda: not bot.enabled)
    assert not channel.state()["confirmed"]
    assert channel.state()["account_name"] == ""
    assert model.calls == []
