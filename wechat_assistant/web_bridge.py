"""Opt-in free Web channel over private subprocess pipes, never an HTTP webhook."""

import base64
import json
import os
import queue
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from .bot import GroupEvent, Session
from .settings import ROOT
from .store import AppError


class WebBridge:
    def __init__(self, bot, work, node=None):
        self.bot, self.root = bot, Path(work) / "bot" / "wechaty"
        self.node = node or os.environ.get("WECHAT_ASSISTANT_NODE", r"E:\node.js\node.exe")
        self.lock, self.write_lock, self.operation = threading.RLock(), threading.Lock(), threading.Lock()
        self.process, self.pending = None, {}
        self.phase, self.qr, self.scan_status = "disconnected", "", None
        self.account, self.session, self.name, self.room = "", "", "", ""
        self.ready, self.confirmed, self.enabled = False, False, False
        self.last_heartbeat = 0

    def installed(self):
        return Path(self.node).is_file() and (self.root / "node_modules/wechaty/package.json").is_file()

    def state(self):
        with self.lock:
            # Only explicit page requests receive the temporary QR; no logs/files.
            image = None
            if self.qr and self.scan_status == 2:
                import qrcode
                from qrcode.image.svg import SvgPathFillImage
                svg = qrcode.make(self.qr, image_factory=SvgPathFillImage).to_string()
                image = "data:image/svg+xml;base64," + base64.b64encode(svg).decode("ascii")
            return {"installed": self.installed(), "phase": self.phase, "qr_image": image,
                    "scan_status": self.scan_status, "account_id": self.account, "account_name": self.name,
                    "session": self.session, "ready": self.ready, "confirmed": self.confirmed,
                    "enabled": self.enabled and self.bot.enabled}

    def _rpc(self, op, timeout=10, **body):
        identifier, result = uuid.uuid4().hex, queue.Queue(maxsize=1)
        with self.lock:
            process = self.process
            if not process or process.poll() is not None:
                raise AppError("免费微信渠道未运行，请重新连接。", 409)
            self.pending[identifier] = result
        try:
            with self.write_lock:
                process.stdin.write(json.dumps({"id": identifier, "op": op, **body}, ensure_ascii=False) + "\n")
                process.stdin.flush()
            reply = result.get(timeout=timeout)
            if not reply.get("ok"):
                message = "未找到唯一的完整同名群，请核对群名。" if reply.get("code") == "group_not_unique" else "渠道操作未完成或身份已变化，请重新连接并核验。"
                raise AppError(message, 409)
            return reply.get("result", {})
        except AppError:
            raise
        except Exception:
            raise AppError("渠道操作超时或连接中断；没有自动重试。", 504) from None
        finally:
            with self.lock:
                self.pending.pop(identifier, None)

    def connect(self):
        if not self.operation.acquire(blocking=False):
            raise AppError("渠道操作正在进行，请稍后再试。", 409)
        try:
            self.disconnect()
            if not self.installed():
                raise AppError("请先运行 scripts/install-free-bot.ps1 安装免费渠道。", 409)
            self.root.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "bridge/wechaty/worker.mjs", self.root / "worker.mjs")
            env = {**os.environ, "WECHATY_LOG": "silent", "WECHATY_PUPPET": "wechaty-puppet-wechat4u"}
            # Model and Reader secrets never need to enter this child process.
            for key in list(env):
                if any(word in key.upper() for word in ("API_KEY", "API_TOKEN", "PUPPET_SERVICE_TOKEN", "PUPPET_PADLOCAL_TOKEN")):
                    env.pop(key)
            process = subprocess.Popen([self.node, "worker.mjs"], cwd=self.root, env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            with self.lock:
                self.process, self.phase, self.last_heartbeat = process, "starting", time.monotonic()
            threading.Thread(target=self._read, args=(process,), daemon=True).start()
            threading.Thread(target=self._watch, args=(process,), daemon=True).start()
            self._rpc("start", timeout=30)
            return self.state()
        except Exception:
            self.disconnect()
            raise
        finally:
            self.operation.release()

    def _watch(self, process):
        while process.poll() is None:
            time.sleep(5)
            with self.lock:
                if self.process is not process:
                    return
                stale = time.monotonic() - self.last_heartbeat > 25
            if stale:
                self.disconnect()
                return

    def _read(self, process):
        try:
            while True:
                line = process.stdout.readline(32769)
                if not line:
                    break
                if len(line) > 32768:
                    break
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(data, dict):
                    continue
                with self.lock:
                    if self.process is not process:
                        return
                    self.last_heartbeat = time.monotonic()
                    pending = self.pending.get(data.get("reply"))
                if pending:
                    try:
                        pending.put_nowait(data)
                    except queue.Full:
                        pass
                else:
                    self._event(data)
        finally:
            with self.lock:
                current = self.process is process
            if current:
                self.disconnect()

    def _event(self, data):
        kind, stop = data.get("event"), False
        with self.lock:
            if kind == "scan":
                self.phase, self.scan_status = "scan", data.get("status")
                qr = data.get("qr", "")
                self.qr = qr if isinstance(qr, str) and len(qr) <= 2048 else ""
                self.account = self.session = self.room = self.name = ""
                self.ready = self.confirmed = self.enabled = False
                stop = True
            elif kind == "profile":
                account, session, name = data.get("account"), data.get("session"), data.get("name")
                if not all(isinstance(v, str) and 0 < len(v) <= 200 for v in (account, session)) or not isinstance(name, str):
                    return
                if (account, session) != (self.account, self.session):
                    self.room, self.confirmed, self.enabled, stop = "", False, False, True
                self.account, self.session, self.name = account, session, name[:200]
                self.ready, self.qr, self.phase = data.get("ready") is True, "", "online"
            elif kind in {"offline", "error"}:
                self.phase, self.qr = ("error" if kind == "error" else "disconnected"), ""
                self.account = self.session = self.room = self.name = ""
                self.ready = self.confirmed = self.enabled = False
                stop = True
            elif kind == "heartbeat" and data.get("online") is False and self.account:
                self.phase, self.qr = "disconnected", ""
                self.account = self.session = self.room = self.name = ""
                self.ready = self.confirmed = self.enabled = False
                stop = True
            elif kind == "message" and self.enabled and self.confirmed and self.ready:
                if data.get("session") != self.session or data.get("account") != self.account or data.get("room") != self.room:
                    return
                if any(not isinstance(data.get(k), str) or not 1 <= len(data[k]) <= 2048 for k in ("id", "sender", "text")) or type(data.get("timestamp")) not in {int, float}:
                    return
                event = GroupEvent("web:" + self.account, "web:" + self.room, "web:" + data["sender"],
                    data["id"], data["timestamp"], data["text"], mention_evidence="inferred")
                # The core refuses concurrent model calls; never block the pipe reader.
                threading.Thread(target=self.bot.handle, args=(event,), daemon=True).start()
        if stop:
            # A send can be waiting on a response from this reader. Keep reading
            # so that invalidating a session never deadlocks its acknowledgement.
            threading.Thread(target=self.bot.stop, daemon=True).start()

    def confirm(self, session):
        if not self.operation.acquire(blocking=False):
            raise AppError("渠道操作正在进行，请稍后再试。", 409)
        try:
            self.pause()
            config = self.bot.store.config()
            if config["trigger"] != "all_text":
                raise AppError("免费 Web 渠道用于群内普通文字回复；请先保存该触发方式。", 409)
            with self.lock:
                if not self.ready or not session or session != self.session:
                    raise AppError("登录尚未就绪或已变化，请刷新后核对小号。", 409)
                account = self.account
            result = self._rpc("bind", timeout=25, session=session, name=config["group_name"])
            room = result.get("room")
            with self.lock:
                if (self.account, self.session) != (account, session) or not self.ready or not isinstance(room, str) or not 1 <= len(room) <= 200 or result.get("session") != session or result.get("account") != account or result.get("name") != config["group_name"]:
                    raise AppError("账号或群信息变化，未完成绑定。", 409)
                self.room, self.confirmed = room, True
            self.bot.bind_session(Session("web:" + account, "web:" + room, True), self._send)
            return self.state()
        finally:
            self.operation.release()

    def enable(self, session):
        with self.lock:
            if not session or session != self.session or not self.confirmed or not self.ready:
                raise AppError("请先确认小号身份并核验测试群。", 409)
            account, room = self.account, self.room
        if self.bot.store.config()["trigger"] != "all_text":
            raise AppError("当前触发方式不支持免费 Web 渠道。", 409)
        try:
            self.bot.enable()
            self._rpc("enable", session=session, account=account, room=room)
            with self.lock:
                if self.session != session or not self.confirmed:
                    raise AppError("账号已变化，未启用回复。", 409)
                self.enabled = True
            return self.state()
        except Exception:
            self.pause()
            raise

    def _send(self, account, room, text):
        with self.lock:
            if not self.enabled or not self.ready or not self.confirmed or account != "web:" + self.account or room != "web:" + self.room:
                raise AppError("渠道身份或目标已变化，不发送。", 409)
            session, raw_account, raw_room = self.session, self.account, self.room
        result = self._rpc("send", timeout=8, session=session, account=raw_account, room=raw_room, text=text)
        if result.get("submitted") is not True:
            raise AppError("发送结果不明，已停止自动回复。", 502)

    def pause(self):
        with self.lock:
            self.enabled = False
            running = self.process is not None and self.process.poll() is None
        self.bot.stop()
        if running:
            try:
                self._rpc("disable", timeout=3)
            except AppError:
                self.disconnect()

    def disconnect(self):
        with self.lock:
            process, self.process = self.process, None
            self.account = self.session = self.name = self.room = self.qr = ""
            self.ready = self.confirmed = self.enabled = False
            self.phase, self.scan_status = "disconnected", None
            for pending in self.pending.values():
                try:
                    pending.put_nowait({"ok": False})
                except queue.Full:
                    pass
        self.bot.stop()
        if process:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            for pipe in (process.stdin, process.stdout):
                try:
                    pipe.close()
                except (OSError, ValueError):
                    pass
