"""Loopback workbench with explicit, bounded small-account group previews."""

import asyncio
import secrets
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .engine import CowClient, Engine, MeteredModel
from .bot import BotStore, GroupBot
from .web_bridge import WebBridge
from .settings import Credentials, PROVIDERS, WORK
from .store import AppError, Store
from .wechat import WeChatCheck, initial_status
from .tracememo import CREDENTIAL_NAME, TraceMemoReader, TraceMemoTrial, initial_status as initial_tracememo_status, validate_token

STATIC = Path(__file__).parent / "static"


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Generate(StrictBody):
    kind: str
    provider: str
    title: str = Field(default="手动导入", min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=16000)
    intent: str = Field(default="", max_length=1000)
    relationship: str = Field(default="同事", max_length=40)
    source_id: str | None = Field(default=None, min_length=1, max_length=64)
    reviewed: StrictBool = False


class SaveDraft(StrictBody):
    source_id: str
    text: str = Field(min_length=1, max_length=6000)


class SaveVoice(StrictBody):
    rules: str = Field(max_length=4000)


class SaveKey(StrictBody):
    key: str = Field(max_length=1000)


class Budget(StrictBody):
    amount: float = Field(ge=0.01, le=1000, allow_inf_nan=False)


class Binding(StrictBody):
    name: str = Field(min_length=1, max_length=100)
    kind: str


class EmptyBody(StrictBody):
    pass


class TrialGroup(StrictBody):
    name: str = Field(min_length=1, max_length=100)


class TrialPreview(StrictBody):
    ticket: str = Field(min_length=1, max_length=100)
    trial_confirmed: StrictBool


class BotConfig(StrictBody):
    group_name: str = Field(min_length=1, max_length=100)
    provider: str
    trigger: str = "mentions"


class BotPreview(StrictBody):
    text: str = Field(min_length=1, max_length=2000)
    scenario: str


class BotSession(StrictBody):
    session: str = Field(min_length=1, max_length=200)


def create_app(work=WORK, credentials=None, client=None, store=None, wechat=None, tracememo=None, bot=None, bridge=None):
    store = store or Store(work / "data" / "assistant.sqlite3")
    credentials = credentials or Credentials()
    client = client or CowClient(work)
    engine = Engine(store, credentials, client)
    bot = bot or GroupBot(BotStore(work / "bot" / "bot.sqlite3"), MeteredModel(store, credentials, client))
    bridge = bridge or WebBridge(bot, work)
    token = secrets.token_urlsafe(32)
    gate = threading.Lock()
    wechat = wechat or WeChatCheck()
    check_gate = threading.Lock()
    last_check = initial_status()
    tracememo = tracememo or TraceMemoReader()
    trace_gate = threading.Lock()
    last_trace_check = initial_tracememo_status()
    trace_trial = TraceMemoTrial(tracememo, store)

    def trace_token():
        try:
            return credentials.get(CREDENTIAL_NAME)
        except Exception:
            raise AppError("无法访问 Windows 凭据管理器，请检查当前用户会话。", 503) from None

    @asynccontextmanager
    async def lifespan(app):
        async def clean_periodically():
            while True:
                await asyncio.sleep(3600)
                await asyncio.to_thread(store.cleanup)
                await asyncio.to_thread(bot.store.cleanup)
        task = asyncio.create_task(clean_periodically())
        yield
        task.cancel()
        bridge.disconnect()
        try:
            await task
        except asyncio.CancelledError:
            pass

    app = FastAPI(title="微信小助手", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.store, app.state.token = store, token
    app.state.bot = bot
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_access(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            if not secrets.compare_digest(request.headers.get("x-app-token", ""), token):
                return JSONResponse({"error": "页面凭据已失效，请刷新页面。"}, status_code=403)
            origin = request.headers.get("origin")
            if origin and origin.rstrip("/") != str(request.base_url).rstrip("/"):
                return JSONResponse({"error": "请求来源不正确。"}, status_code=403)
            if request.method in ["POST", "PUT", "PATCH"] and not request.headers.get("content-type", "").startswith("application/json"):
                return JSONResponse({"error": "请求格式须为 JSON。"}, status_code=415)
            if request.method not in ["GET", "HEAD"] and len(await request.body()) > 150000:
                return JSONResponse({"error": "内容过大。"}, status_code=413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(AppError)
    async def business_error(request, error):
        return JSONResponse({"error": str(error)}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        # Pydantic errors include raw inputs; never reflect credentials or chat text.
        return JSONResponse({"error": "字段格式或长度不正确，请检查输入。"}, status_code=422)

    @app.get("/", response_class=HTMLResponse)
    def index():
        return (STATIC / "index.html").read_text(encoding="utf-8").replace("APP_TOKEN_VALUE", token)

    @app.get("/api/state")
    def state():
        providers = []
        for provider, info in PROVIDERS.items():
            try:
                configured = bool(credentials.get(provider))
            except Exception:
                configured = False
            providers.append({"id": provider, **info, "configured": configured})
        try:
            trace_configured, credentials_available = bool(trace_token()), True
        except AppError:
            trace_configured, credentials_available = False, False
        return {"providers": providers, "usage": store.usage(), "voice": store.voice(),
                "history": store.history(), "cow_ready": client.ready(), "phase": 2, "cloud": "未连接",
                "wechat": {**last_check, "bindings": store.wechat_bindings()},
                "tracememo": {**last_trace_check, "token_configured": trace_configured,
                              "credentials_available": credentials_available}}

    @app.post("/api/tracememo/check")
    def check_tracememo(body: EmptyBody):
        nonlocal last_trace_check
        if not trace_gate.acquire(blocking=False):
            raise AppError("迹忆连接检查正在进行，请稍后再试。", 409)
        try:
            last_trace_check = tracememo.check(trace_token())
            return last_trace_check
        finally:
            trace_gate.release()

    @app.get("/api/bot")
    def bot_state():
        return {**bot.state(), "channel": bridge.state()}

    @app.post("/api/bot/config")
    def bot_config(body: BotConfig):
        bridge.disconnect()
        return bot.configure(body.group_name, body.provider, body.trigger)

    @app.post("/api/bot/preview")
    def bot_preview(body: BotPreview):
        return bot.preview(body.text, body.scenario)

    @app.post("/api/bot/stop")
    def bot_stop(body: EmptyBody):
        bridge.pause()
        return {"enabled": False}

    @app.post("/api/bot/channel/connect")
    def bot_connect(body: EmptyBody):
        if bot.store.config()["trigger"] != "all_text":
            raise AppError("免费 Web 渠道需先保存“群内普通文字都会回复”。", 409)
        return bridge.connect()

    @app.post("/api/bot/channel/disconnect")
    def bot_disconnect(body: EmptyBody):
        bridge.disconnect()
        return {"enabled": False}

    @app.post("/api/bot/channel/confirm")
    def bot_confirm(body: BotSession):
        return bridge.confirm(body.session)

    @app.post("/api/bot/channel/enable")
    def bot_enable(body: BotSession):
        provider = bot.store.config()["provider"]
        try:
            configured = credentials.get(provider)
        except Exception:
            raise AppError("无法读取 Windows 凭据管理器。", 503) from None
        if not configured:
            raise AppError("请先保存所选模型的 API Key。", 409)
        return bridge.enable(body.session)

    @app.post("/api/tracememo/token")
    def save_tracememo_token(body: SaveKey):
        nonlocal last_trace_check
        value = validate_token(body.key)
        if not trace_gate.acquire(blocking=False):
            raise AppError("迹忆连接检查正在进行，请稍后再试。", 409)
        try:
            try:
                credentials.set(CREDENTIAL_NAME, value)
            except Exception:
                raise AppError("Token 未能写入 Windows 凭据管理器，请检查当前用户会话。", 503) from None
            last_trace_check = initial_tracememo_status()
            trace_trial.invalidate()
            return {"configured": bool(value)}
        finally:
            trace_gate.release()

    @app.post("/api/tracememo/group")
    def lookup_trial_group(body: TrialGroup):
        if not trace_gate.acquire(blocking=False):
            raise AppError("迹忆操作正在进行，请稍后再试。", 409)
        try:
            return trace_trial.lookup(trace_token(), body.name)
        finally:
            trace_gate.release()

    @app.post("/api/tracememo/preview")
    def preview_trial_group(body: TrialPreview):
        if not trace_gate.acquire(blocking=False):
            raise AppError("迹忆操作正在进行，请稍后再试。", 409)
        try:
            return trace_trial.preview(trace_token(), body.ticket, body.trial_confirmed)
        finally:
            trace_gate.release()

    @app.post("/api/wechat/check")
    def check_wechat(body: EmptyBody):
        nonlocal last_check
        if not check_gate.acquire(blocking=False):
            raise AppError("兼容性检查正在进行，请稍后再试。", 409)
        try:
            last_check = wechat.check()
            return last_check
        finally:
            check_gate.release()

    @app.post("/api/wechat/bindings")
    def add_binding(body: Binding):
        return store.add_wechat_binding(body.name, body.kind)

    @app.delete("/api/wechat/bindings/{binding_id}")
    def remove_binding(binding_id: str):
        store.remove_wechat_binding(binding_id)
        return {"removed": True}

    @app.post("/api/providers/{provider}/key")
    def save_key(provider: str, body: SaveKey):
        if provider not in PROVIDERS:
            raise AppError("不支持的服务商。")
        value = body.key.strip()
        if any(c.isspace() for c in value):
            raise AppError("密钥包含空白字符，请检查。")
        try:
            credentials.set(provider, value)
        except Exception:
            raise AppError("密钥未能写入 Windows 凭据管理器，请检查当前用户会话。", 503) from None
        return {"configured": bool(value)}

    @app.post("/api/budget")
    def budget(body: Budget):
        store.set_setting("budget", round(body.amount, 2))
        return store.usage()

    @app.post("/api/voice")
    def voice(body: SaveVoice):
        return store.save_voice(body.rules.strip())

    @app.post("/api/generate")
    def generate(body: Generate):
        if body.kind not in ["summary", "draft", "voice"]:
            raise AppError("不支持的处理方式。")
        if not body.text.strip():
            raise AppError("请先输入原文。")
        if body.kind == "draft" and not body.intent.strip():
            raise AppError("请说明你想怎样回复。")
        if not gate.acquire(blocking=False):
            raise AppError("上一项任务还在处理中，请稍后再试。", 409)
        try:
            if body.source_id:
                source = store.get_source(body.source_id)
                if body.text != source["body"] or body.title.strip() != source["title"]:
                    raise AppError("原文与保存的预览不一致，请重新打开记录后处理。", 409)
                if source.get("origin", {}).get("kind") == "tracememo" and not body.reviewed:
                    raise AppError("请先核对预览原文，再确认提交给所选模型。", 409)
            else:
                source = store.source(body.title.strip() or "手动导入", body.text)
            return engine.run(body.kind, body.provider, source, body.intent, body.relationship)
        finally:
            gate.release()

    @app.get("/api/sources/{source_id}")
    def source_details(source_id: str):
        return store.details(source_id)

    @app.delete("/api/sources/{source_id}")
    def delete_source(source_id: str):
        store.delete_source(source_id)
        return {"deleted": True}

    @app.post("/api/drafts")
    def save_draft(body: SaveDraft):
        result = store.save_result(body.source_id, "edited_draft", {"message": body.text}, "user")
        return {"id": result, "saved": True}

    @app.post("/api/cleanup")
    def cleanup():
        return {"deleted": store.cleanup(), "bot_deleted": bot.store.cleanup()}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
