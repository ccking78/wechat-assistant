"""Real Chromium workflow test with an explicitly substituted unpaid model."""
import os
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
import httpx

from wechat_assistant.app import create_app
from wechat_assistant.tracememo import TraceMemoReader
from test_workflows import FixtureModel, MemoryCredentials
from test_wechat import UnavailableWeChat
from test_tracememo_preview import TraceFixture, GROUP


@pytest.mark.skipif(os.environ.get("RUN_BROWSER_TESTS") != "1", reason="Opt-in Chromium integration test")
def test_browser_workflow(tmp_path):
    from playwright.sync_api import expect, sync_playwright
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    model = FixtureModel()
    wechat = UnavailableWeChat()
    trace_requests = []
    trace_ready = False
    preview_fixture = TraceFixture()

    def trace_handler(request):
        trace_requests.append(request.url.path)
        if request.url.path.endswith("/health"):
            return httpx.Response(200, json={"ok": True, "ready": trace_ready,
                "service": "TraceMemo Reader", "version": "2.5.1",
                "skill": {"version": "1.3.0", "available": True}})
        if request.url.path.endswith("/skill/tracememo-reader"):
            return httpx.Response(200, json={"version": "1.3.0"})
        return preview_fixture(request)

    app = create_app(tmp_path, MemoryCredentials(), model, wechat=wechat,
                     tracememo=TraceMemoReader(httpx.MockTransport(trace_handler)))
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(.05)
    assert server.started
    artifacts = Path(os.environ.get("BROWSER_ARTIFACTS", str(tmp_path)))
    artifacts.mkdir(parents=True, exist_ok=True)
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1500, "height": 1100}, device_scale_factor=1)
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}")
            page.wait_for_load_state("networkidle")
            page.screenshot(path=str(artifacts / "workbench-empty.png"), full_page=True)
            assert wechat.calls == 0
            page.get_by_role("button", name="群机器人", exact=True).click()
            expect(page.locator("#bot-channel")).to_have_text("尚未连接，自动回复不可用")
            expect(page.locator("#bot-enable")).to_be_disabled()
            page.get_by_label("机器人测试群完整名称", exact=True).fill("虚构机器人群")
            page.get_by_role("button", name="保存机器人设置", exact=True).click()
            page.get_by_text("机器人设置已保存；自动回复保持暂停，群身份尚待接入后核验。", exact=True).wait_for()
            page.get_by_label("虚构测试问题", exact=True).fill("@虚构机器人 推荐一种小游戏")
            page.get_by_label("测试场景", exact=True).select_option("literal")
            page.get_by_role("button", name="测试规则并生成预览（不发送）", exact=True).click()
            expect(page.locator("#bot-preview-result")).to_contain_text("已拦截 · 未调用模型")
            assert model.calls == []
            page.get_by_label("测试场景", exact=True).select_option("mentioned")
            page.get_by_role("button", name="测试规则并生成预览（不发送）", exact=True).click()
            expect(page.locator("#bot-preview-result")).to_contain_text("回复预览 · 没有发送")
            assert model.calls[-1][0] == "deepseek"
            page.get_by_label("机器人使用的模型", exact=True).select_option("aliyun")
            page.get_by_role("button", name="保存机器人设置", exact=True).click()
            expect(page.locator("#bot-save")).to_be_enabled()
            page.get_by_role("button", name="测试规则并生成预览（不发送）", exact=True).click()
            expect(page.locator("#bot-preview-result")).to_contain_text("回复预览 · 没有发送")
            assert model.calls[-1][0] == "aliyun"
            page.get_by_label("回复触发方式", exact=True).select_option("all_text")
            page.get_by_role("button", name="保存机器人设置", exact=True).click()
            expect(page.locator("#bot-save")).to_be_enabled()
            page.get_by_label("测试场景", exact=True).select_option("unmentioned")
            page.get_by_role("button", name="测试规则并生成预览（不发送）", exact=True).click()
            expect(page.locator("#bot-preview-result")).to_contain_text("回复预览 · 没有发送")
            assert app.state.bot.store.config()["trigger"] == "all_text"
            page.screenshot(path=str(artifacts / "group-bot-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=str(artifacts / "group-bot-mobile.png"), full_page=True)
            page.set_viewport_size({"width": 1500, "height": 1100})
            model.calls.clear()
            page.get_by_role("button", name="微信接入", exact=True).click()
            assert trace_requests == []
            page.get_by_role("button", name="检查迹忆连接", exact=True).click()
            expect(page.locator("#tracememo-status")).to_have_text("等待迹忆完成数据库连接")
            trace_ready = True
            page.get_by_label("迹忆 API Token", exact=True).fill("a" * 43)
            page.get_by_role("button", name="保存 Token", exact=True).click()
            page.get_by_text("Token 已保存，请点击检查迹忆连接。", exact=True).wait_for()
            expect(page.locator("#tracememo-token")).to_have_value("")
            page.get_by_role("button", name="检查迹忆连接", exact=True).click()
            expect(page.locator("#tracememo-status")).to_have_text("迹忆连接已验证")
            page.screenshot(path=str(artifacts / "tracememo-connection.png"), full_page=True)
            page.get_by_label("测试群完整名称", exact=True).fill(GROUP)
            page.get_by_role("button", name="核验测试群", exact=True).click()
            expect(page.locator("#trial-group-status")).to_contain_text("已唯一匹配")
            expect(page.get_by_role("button", name="读取文字并预览", exact=True)).to_be_disabled()
            page.locator("#trial-confirm").check()
            page.get_by_role("button", name="读取文字并预览", exact=True).click()
            expect(page.locator("#source-title")).to_have_value(GROUP)
            expect(page.locator("#source-text")).to_have_attribute("readonly", "")
            expect(page.get_by_role("button", name="生成摘要", exact=True)).to_be_disabled()
            assert model.calls == []
            page.screenshot(path=str(artifacts / "tracememo-preview.png"), full_page=True)
            page.get_by_role("button", name="已核对原文，允许生成摘要或草稿", exact=True).click()
            page.get_by_role("button", name="生成摘要", exact=True).click()
            page.get_by_text("摘要已生成，点击引用可核对原文。", exact=True).wait_for()
            expect(page.locator("#summary .scope")).to_contain_text("小号试验")
            assert len(model.calls) == 1
            model.calls.clear()
            page.get_by_role("button", name="微信接入", exact=True).click()
            page.get_by_role("button", name="检查兼容性", exact=True).click()
            page.get_by_text("兼容性检查完成；没有读取微信消息。", exact=True).wait_for()
            expect(page.locator("#wechat-status")).to_have_text("当前微信无法通过控件读取")
            page.get_by_label("完整备注名或群名", exact=True).fill("虚构测试群")
            page.get_by_label("测试会话类型").select_option("group")
            page.get_by_role("button", name="登记会话", exact=True).click()
            page.get_by_text("已登记测试会话，实际会话尚未核验；读取仍暂停。", exact=True).wait_for()
            expect(page.locator("#wechat-bindings")).to_contain_text("群聊 · 待核验")
            page.screenshot(path=str(artifacts / "wechat-compatibility.png"), full_page=True)
            assert wechat.calls == 1 and model.calls == []
            page.get_by_role("button", name="返回手动文本工作台", exact=True).click()
            page.get_by_role("button", name="载入示例文字").click()
            page.get_by_role("button", name="生成摘要", exact=True).click()
            page.get_by_text("摘要已生成，点击引用可核对原文。", exact=True).wait_for()
            assert page.locator(".citation").count() == 1
            page.locator(".citation").click()
            assert page.locator("#source-text").evaluate("e => e.selectionEnd > e.selectionStart")
            page.get_by_label("这次想表达什么？").fill("先确认需求")
            page.get_by_role("button", name="生成回复草稿", exact=True).click()
            page.get_by_text("草稿已生成，可修改后复制。", exact=True).wait_for()
            page.locator("#draft-text").fill("收到，我先核对一下。")
            page.get_by_role("button", name="保存修改", exact=True).click()
            page.get_by_text("草稿修改已保存。", exact=True).wait_for()
            page.screenshot(path=str(artifacts / "workbench-result.png"), full_page=True)
            page.reload();page.wait_for_load_state("networkidle")
            page.locator(".history-open").first.click()
            expect(page.locator("#draft-text")).to_have_value("收到，我先核对一下。")
            page.get_by_role("button", name="我的口吻", exact=True).click()
            page.get_by_label("本人回复样本", exact=True).fill("收到，我确认后再回复你。\n好，先把需求发我。")
            page.get_by_role("button", name="生成规则提案", exact=True).click()
            page.get_by_text("规则提案已生成，请审核后保存。", exact=True).wait_for()
            assert app.state.store.voice()["id"] == 0
            page.get_by_role("button", name="确认并保存规则", exact=True).click()
            page.get_by_text("口吻规则已确认并保存。", exact=True).wait_for()
            assert app.state.store.voice()["id"] == 1
            page.get_by_role("button", name="消息工作台", exact=True).click()
            page.get_by_label("本次使用的模型").select_option("deepseek")
            page.get_by_role("button", name="生成摘要", exact=True).click()
            page.get_by_text("摘要已生成，点击引用可核对原文。", exact=True).wait_for()
            assert model.calls[-1][0] == "deepseek"
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=str(artifacts / "workbench-mobile.png"), full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.get_by_role("button", name="微信接入", exact=True).click()
            expect(page.locator("#wechat-bindings")).to_contain_text("虚构测试群")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=str(artifacts / "wechat-mobile.png"), full_page=True)
            page.get_by_role("button", name="模型与用量", exact=True).click()
            page.get_by_label("每月应用预算（元）").fill("1")
            page.get_by_role("button", name="保存预算", exact=True).click()
            page.get_by_text("预算已更新。", exact=True).wait_for()
            assert app.state.store.usage()["limit"] == 1
            assert errors == []
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
