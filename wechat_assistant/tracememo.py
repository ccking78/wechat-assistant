"""TraceMemo connection checks. This module has no message or send endpoints."""

import json
import re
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

    def _get(self, path, token=None, max_bytes=8192):
        # Keep this allowlist explicit: a connection check must not read chats.
        if path not in {"/health", "/skill/tracememo-reader"}:
            raise ValueError("Unsupported connection-check endpoint")
        headers = {"Authorization": "Bearer " + token} if token else {}
        with httpx.Client(transport=self.transport, timeout=4, trust_env=False,
                          follow_redirects=False) as client:
            with client.stream("GET", self.base_url + path, headers=headers) as response:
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
                    "message": "迹忆服务与 Token 已验证。消息同步仍等待小号范围确认及实际会话核验。"}
        except AppError as error:
            return {**result, "status": "token_invalid" if error.status == 401 else "check_failed",
                    "message": str(error)}
        except httpx.RequestError:
            return {**result, "status": "unavailable",
                    "message": "无法连接本机迹忆。请保持迹忆运行，再检查连接。"}
        except Exception:
            return {**result, "status": "check_failed",
                    "message": "迹忆返回内容不符合已核验接口；没有读取聊天，请先检查版本。"}
