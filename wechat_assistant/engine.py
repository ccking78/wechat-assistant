"""Tool-free, stateless CowAgent calls with validated source citations."""

import importlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

from .settings import COW_COMMIT, PROVIDERS, ROOT
from .store import AppError

MAX_OUTPUT = 2048


def skill_text(name):
    text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
    return text.split("---", 2)[2].strip()


class CowClient:
    def __init__(self, work):
        self.work = work
        self.root = Path(os.environ.get("COWAGENT_SOURCE", str(work / "vendor" / "CowAgent")))
        self.client = None

    def ready(self):
        return (self.root / "models/openai/openai_http_client.py").exists()

    def call(self, provider, key, messages):
        if not self.ready():
            raise AppError("CowAgent 未安装。请先运行安装脚本。", 503)
        if self.client is None:
            head = subprocess.check_output(["git", "-C", str(self.root), "rev-parse", "HEAD"], text=True).strip()
            if head != COW_COMMIT:
                raise AppError("CowAgent 版本与锁定记录不符，请按安装说明恢复版本。", 503)
            os.environ["COW_DATA_DIR"] = str(self.work / "cow-runtime")
            sys.path.insert(0, str(self.root))
            module = importlib.import_module("models.openai.openai_http_client")
            # No Agent/session/memory module is instantiated.
            self.client = module.OpenAIHTTPClient(timeout=90)
        extras = {"enable_thinking": False} if provider == "aliyun" else {"thinking": {"type": "disabled"}}
        return self.client.chat_completions(
            api_key=key, api_base=PROVIDERS[provider]["base_url"],
            model=PROVIDERS[provider]["model"], messages=messages,
            response_format={"type": "json_object"}, max_tokens=MAX_OUTPUT,
            stream=False, **extras,
        )


def parse_json(response):
    try:
        choice = response["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise ValueError("incomplete")
        value = json.loads(choice["message"]["content"])
        if not isinstance(value, dict):
            raise ValueError("object required")
        return value
    except (KeyError, IndexError, TypeError, ValueError):
        raise AppError("模型未返回完整的 JSON 结果，本次没有保存生成内容。可缩短原文后重试。", 502) from None


def checked_summary(data, lines):
    if data.get("needs_split") is True:
        raise AppError("本段可提取事项超过单次处理范围，请把原文分段后再生成摘要。", 422)
    items = data.get("items")
    if not isinstance(items, list) or len(items) > 30:
        raise AppError("模型摘要格式不正确。", 502)
    checked = []
    for item in items:
        try:
            category, text = item["category"], item["text"]
            refs = item["sources"]
            if category not in ["important", "reply", "todo", "deadline"] or not isinstance(text, str) or not 1 <= len(text) <= 1200:
                raise ValueError()
            if not isinstance(refs, list) or not 1 <= len(refs) <= 8:
                raise ValueError()
            sources = []
            for ref in refs:
                number, quote = ref["line"], ref["quote"]
                if type(number) is not int or not 1 <= number <= len(lines):
                    raise ValueError()
                if not isinstance(quote, str) or not quote.strip() or quote not in lines[number - 1]:
                    raise ValueError()
                sources.append({"line": number, "quote": quote})
            checked.append({"category": category, "text": text, "sources": sources})
        except (KeyError, TypeError, ValueError):
            raise AppError("模型给出了无法在原文中核对的引用，本次摘要未保存。", 502) from None
    return {"items": checked, "scope": f"仅基于手动提供的 {len(lines)} 行文字；未核实微信历史完整性。"}


class Engine:
    def __init__(self, store, credentials, client):
        self.store, self.credentials, self.client = store, credentials, client
        self.model = MeteredModel(store, credentials, client)

    def run(self, kind, provider, source, intent="", relationship="同事"):
        voice = self.store.voice()
        lines = source["body"].splitlines()
        workflow = "wechat-message-summary" if kind == "summary" else "reply-in-my-voice"
        task = {"operation": kind, "lines": [{"line": n + 1, "text": line} for n, line in enumerate(lines)],
                "intent": intent, "relationship": relationship, "confirmed_voice_rules": voice["rules"]}
        messages = [{"role": "system", "content": skill_text(workflow)},
                    {"role": "user", "content": json.dumps(task, ensure_ascii=False)}]
        data = parse_json(self.model.call(provider, kind, messages))
        if kind == "summary":
            data = checked_summary(data, lines)
            if source.get("origin", {}).get("kind") == "tracememo":
                data["scope"] = f"仅基于小号试验中手动读取的 {len(lines)} 条文字消息（最近 1 小时、最多 20 条）；未核实群聊历史完整性。"
        elif kind == "voice":
            if not isinstance(data.get("proposed_rules"), str) or not 1 <= len(data["proposed_rules"]) <= 4000:
                raise AppError("模型未返回有效口吻规则提案。", 502)
            data = {"proposed_rules": data["proposed_rules"], "confirmed": False}
        else:
            if not isinstance(data.get("message"), str) or not 1 <= len(data["message"]) <= 6000:
                raise AppError("模型未返回有效回复草稿。", 502)
            questions = data.get("questions", [])
            if not isinstance(questions, list) or any(not isinstance(q, str) or len(q) > 1000 for q in questions):
                raise AppError("模型草稿的待确认事项格式错误。", 502)
            data = {"message": data["message"], "questions": questions[:10], "voice_version": voice["id"]}
        result_id = self.store.save_result(source["id"], kind, data, provider)
        return {"id": result_id, "source_id": source["id"], "kind": kind,
                "payload": data, "provider": provider, "expires": source["expires"]}


class MeteredModel:
    """Share only provider calls and the atomic budget, never personal context."""

    def __init__(self, store, credentials, client):
        self.store, self.credentials, self.client = store, credentials, client

    def call(self, provider, kind, messages):
        if provider not in PROVIDERS:
            raise AppError("请选择支持的模型服务商。")
        try:
            key = self.credentials.get(provider)
        except Exception:
            raise AppError("无法读取 Windows 凭据管理器，请检查当前用户会话。", 503) from None
        if not key:
            raise AppError("请先在模型设置中保存该服务商的 API Key。", 409)
        size = len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) + 1024
        if size > 60000:
            raise AppError("本次内容过长，请缩短原文或口吻规则后再试。")
        price = PROVIDERS[provider]
        # UTF-8 bytes plus overhead is a conservative token reservation.
        reserved = math.ceil(size * price["input_price"] + MAX_OUTPUT * price["output_price"])
        reservation = self.store.reserve(provider, kind, reserved)
        try:
            response = self.client.call(provider, key, messages)
        except AppError:
            self.store.settle(reservation, 0)
            raise
        except Exception:
            # Timeout/transport failure may already have incurred a charge.
            self.store.settle(reservation)
            raise AppError("模型调用失败。请检查密钥、账户额度和网络；为避免重复计费未自动重试。费用按预留上限暂记。", 502) from None
        usage = response.get("usage", {}) if isinstance(response, dict) else {}
        inp, out = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if type(inp) is int and type(out) is int and 0 <= inp <= size and 0 <= out <= MAX_OUTPUT:
            cost = math.ceil(inp * price["input_price"] + out * price["output_price"])
            self.store.settle(reservation, cost, inp, out)
        else:
            self.store.settle(reservation)
        return response
