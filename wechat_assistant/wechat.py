"""Bounded, metadata-only WeChat compatibility checks. No chat or input APIs."""

import json
import subprocess
import sys
import time


class WeChatCheck:
    def check(self):
        if sys.platform != "win32":
            return self.result("unsupported_os", "微信接入检查需要 Windows 交互桌面。")
        try:
            process = subprocess.run(
                [sys.executable, "-m", "wechat_assistant.wechat_probe"],
                capture_output=True, encoding="utf-8", timeout=12,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            if process.returncode:
                return self.result("check_failed", "检查未完成；没有读取消息，请稍后重试。")
            data = json.loads(process.stdout)
            if not isinstance(data, dict) or data.get("status") not in {
                "not_running", "locked", "ambiguous", "login_required", "uia_unavailable",
                "controls_detected", "dependency_missing", "check_failed",
            }:
                raise ValueError("Invalid probe result")
            return {**data, "checked_at": time.time(), "reading_enabled": False}
        except subprocess.TimeoutExpired:
            return self.result("timeout", "检查超时并已终止；没有读取消息。")
        except Exception:
            return self.result("check_failed", "检查未完成；没有读取消息，请稍后重试。")

    @staticmethod
    def result(status, message):
        return {"status": status, "message": message, "checked_at": time.time(), "reading_enabled": False}


def initial_status():
    return {"status": "not_checked", "message": "尚未检查；微信读取已暂停。",
            "checked_at": None, "reading_enabled": False}
