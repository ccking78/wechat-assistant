"""Bounded TraceMemo text previews. No send, indexing or scheduling endpoints."""

import hashlib
import json
import re
import secrets
import time

import httpx

from .store import AppError

READER_VERSION = "1.3.0"
CREDENTIAL_NAME = "tracememo"
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")


def initial_status():
    return {"status": "not_checked", "message": "尚未检查迹忆连接。", "checked_at": None,
            "ready": False, "authenticated": False, "reading_enabled": False}


def validate_token(value):
    value = value.strip()
    if value and not TOKEN_PATTERN.fullmatch(value):
        raise AppError("请粘贴迹忆 API Center 复制的完整 Token；这里不填写微信数据库密钥。")
    return value


class TraceMemoReader:
    """Fixed loopback address, no redirects/proxy, bounded JSON, safe diagnostics."""

    base_url = "http://127.0.0.1:6131/api/v1"

    def __init__(self, transport=None):
        self.transport = transport

    def _request(self, method, path, token=None, max_bytes=8192, params=None, body=None):
        if (method, path) not in {("GET", "/health"), ("GET", "/skill/tracememo-reader"),
                                  ("GET", "/contact"), ("POST", "/query/messages")}:
            raise ValueError("Unsupported Reader endpoint")
        headers = {"Authorization": "Bearer " + token} if token else {}
        with httpx.Client(transport=self.transport, timeout=4, trust_env=False,
                          follow_redirects=False) as client:
            with client.stream(method, self.base_url + path, headers=headers, params=params, json=body) as response:
                if response.status_code in (401, 403):
                    raise AppError("迹忆 Token 未通过验证，请从 API Center 重新复制。", 401)
                if response.status_code != 200:
                    raise AppError("迹忆服务返回异常，请检查其主界面。", 502)
                body = bytearray()
                for chunk in response.iter_bytes(chunk_size=8192):
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        raise ValueError("Response limit exceeded")
                result = json.loads(body)
                if not isinstance(result, dict):
                    raise ValueError("Invalid response")
                return result

    def _get(self, path, token=None, max_bytes=8192):
        return self._request("GET", path, token, max_bytes)

    def find_group(self, token, name):
        try:
            data = self._request("GET", "/contact", token, 131072,
                                 params={"filter": name, "type": "group"})
            contacts = data.get("contacts")
            if not isinstance(contacts, list) or len(contacts) > 100:
                raise ValueError("Invalid contacts")
            exact = [c for c in contacts if isinstance(c, dict) and c.get("type") == "group"
                     and any(c.get(k) == name for k in ("m_nsNickName", "remark", "wechatNickname"))]
            if len(exact) != 1:
                raise AppError("未找到唯一的同名群。请核对完整群名；重名时停止试读。", 409)
            identifier = exact[0].get("md5")
            if not isinstance(identifier, str) or not re.fullmatch(r"[a-fA-F0-9]{32}", identifier):
                raise ValueError("Invalid group identifier")
            return {"name": name, "conversation_id": identifier}
        except AppError:
            raise
        except Exception:
            raise AppError("群信息查询未完成或格式不符；没有读取消息。", 502) from None

    def read_text(self, token, group, start, end):
        try:
            data = self._request("POST", "/query/messages", token, 262144, body={
                "scope": {"kind": "conversation", "conversationId": group["conversation_id"]},
                "timeRange": {"kind": "absolute", "startTime": start, "endTime": end},
                "direction": "any", "messageTypes": ["text"], "order": "desc", "limit": 20,
                "excludeSystem": True,
            })
            scope, target = data.get("scope", {}), data.get("target", {})
            messages = data.get("messages")
            if (data.get("status") != "completed" or data.get("coverage", {}).get("state") != "complete"
                    or scope.get("kind") != "conversation" or scope.get("conversationCount") != 1
                    or target.get("type") != "group" or target.get("displayName") != group["name"]
                    or not isinstance(messages, list) or len(messages) > 20
                    or data.get("returnedCount") != len(messages)):
                raise ValueError("Invalid preview contract")
            checked, seen = [], {}
            for message in messages:
                reference, timestamp = message.get("messageRef"), message.get("timestamp")
                text, sender = message.get("text"), message.get("sender")
                if (message.get("messageType") != "text" or not isinstance(reference, str)
                        or not 1 <= len(reference) <= 2048 or type(timestamp) is not int
                        or not start * 1000 <= timestamp <= end * 1000
                        or not isinstance(text, str) or not 1 <= len(text) <= 16000
                        or not isinstance(sender, str) or not 1 <= len(sender) <= 200
                        or message.get("direction") not in {"from_target", "to_target"}):
                    raise ValueError("Invalid text message")
                item = {"ref": reference, "timestamp": timestamp, "sender": sender,
                        "text": text, "direction": message["direction"]}
                if reference in seen:
                    if seen[reference] != item:
                        raise ValueError("Conflicting message identity")
                    continue
                seen[reference] = item
                checked.append(item)
            checked.sort(key=lambda m: (m["timestamp"], m["ref"]))
            return {"messages": checked, "at_limit": len(messages) == 20,
                    "start": start, "end": end}
        except AppError:
            raise
        except Exception:
            raise AppError("消息查询未完成或会话、时间、格式核验失败；未保存本次原文。", 502) from None

    def check(self, token=None):
        result = {**initial_status(), "checked_at": time.time()}
        try:
            health = self._get("/health")
            skill = health.get("skill")
            if (health.get("ok") is not True or health.get("service") != "TraceMemo Reader"
                    or type(health.get("ready")) is not bool or not isinstance(skill, dict)):
                raise ValueError("Invalid health contract")
            version = health.get("version")
            if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
                raise ValueError("Invalid application version")
            result.update(version=version, ready=health["ready"])
            if skill.get("version") != READER_VERSION or skill.get("available") is not True:
                return {**result, "status": "version_mismatch",
                        "message": "迹忆 Reader 接口版本不匹配，请先重新核对发布包与 Skill。"}
            result["reader_version"] = READER_VERSION
            if token:
                validate_token(token)
                # Authenticate against Skill metadata, never contacts or messages.
                contract = self._get("/skill/tracememo-reader", token, max_bytes=98304)
                if contract.get("version") != READER_VERSION:
                    raise ValueError("Invalid authenticated contract")
                result["authenticated"] = True
            if not result["ready"]:
                return {**result, "status": "database_not_ready",
                        "message": "迹忆服务已启动，微信数据库尚未连接。请先完成迹忆连接向导。"}
            if not result["authenticated"]:
                return {**result, "status": "token_required",
                        "message": "迹忆数据库已就绪。请在下方保存 API Center 的 Token，再检查连接。"}
            return {**result, "status": "connected",
                    "message": "迹忆服务与 Token 已验证。小号试读需核验唯一群名并逐次确认范围。"}
        except AppError as error:
            return {**result, "status": "token_invalid" if error.status == 401 else "check_failed",
                    "message": str(error)}
        except httpx.RequestError:
            return {**result, "status": "unavailable",
                    "message": "无法连接本机迹忆。请保持迹忆运行，再检查连接。"}
        except Exception:
            return {**result, "status": "check_failed",
                    "message": "迹忆返回内容不符合已核验接口；没有读取聊天，请先检查版本。"}


class TraceMemoTrial:
    """One-use, five-minute group selection. Account identity remains user-attested."""

    def __init__(self, reader, store, clock=time.time):
        self.reader, self.store, self.clock = reader, store, clock
        self.selection = None

    def invalidate(self):
        self.selection = None

    @staticmethod
    def token_digest(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def require_ready(self, token):
        if not token:
            raise AppError("请先保存迹忆 API Token。", 409)
        status = self.reader.check(token)
        if status["status"] != "connected":
            self.invalidate()
            raise AppError(status["message"], 409)

    def lookup(self, token, name):
        self.invalidate()
        name = name.strip()
        if not name or any(ord(c) < 32 for c in name):
            raise AppError("请填写测试群的完整名称。")
        self.require_ready(token)
        group = self.reader.find_group(token, name)
        ticket = secrets.token_urlsafe(32)
        self.selection = {"ticket": ticket, "group": group, "token_digest": self.token_digest(token),
                          "expires": self.clock() + 300}
        return {"ticket": ticket, "name": name, "expires": self.selection["expires"],
                "window_minutes": 60, "limit": 20, "account_verification": "user_attested"}

    def preview(self, token, ticket, trial_confirmed):
        if trial_confirmed is not True:
            raise AppError("请确认迹忆仍连接小号，并接受本次试验范围。", 409)
        selection = self.selection
        self.invalidate()  # Double-clicks and uncertain failures require a new lookup.
        if (not selection or not token or not secrets.compare_digest(ticket, selection["ticket"])
                or selection["expires"] <= self.clock()
                or self.token_digest(token) != selection["token_digest"]):
            raise AppError("群选择已过期或凭据发生变化，请重新核验群名。", 409)
        self.require_ready(token)
        group = self.reader.find_group(token, selection["group"]["name"])
        if group != selection["group"]:
            raise AppError("实际群身份发生变化，请停止读取并重新确认。", 409)
        end = int(self.clock())
        batch = self.reader.read_text(token, group, end - 3600, end)
        scope_digest = hashlib.sha256((selection["token_digest"] + group["conversation_id"]).encode()).hexdigest()
        return self.store.trace_preview(scope_digest, group["name"], batch)
