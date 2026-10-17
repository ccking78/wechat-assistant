"""Expiring content, confirmed voice rules, and atomic cost reservations."""

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DAY = 86400


class AppError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


class Store:
    def __init__(self, path: Path, clock=time.time):
        self.path = path
        self.clock = clock
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sources (
              id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE NOT NULL,
              title TEXT NOT NULL, body TEXT NOT NULL, created REAL NOT NULL, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS results (
              id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
              kind TEXT NOT NULL, payload TEXT NOT NULL, provider TEXT NOT NULL,
              created REAL NOT NULL, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS usage (
              id TEXT PRIMARY KEY, month TEXT NOT NULL, provider TEXT NOT NULL,
              kind TEXT NOT NULL, amount INTEGER NOT NULL, status TEXT NOT NULL,
              input_tokens INTEGER, output_tokens INTEGER, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS voice_versions (
              id INTEGER PRIMARY KEY AUTOINCREMENT, rules TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS wechat_bindings (
              id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, created REAL NOT NULL);
            """)
        self.cleanup()

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA secure_delete=ON")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def cleanup(self):
        now = self.clock()
        with self.db() as db:
            deleted = db.execute("DELETE FROM sources WHERE expires<=?", (now,)).rowcount
            # Reservations survive crashes and remain charged conservatively.
            db.execute("UPDATE usage SET status='uncertain' WHERE status='reserved' AND created<?", (now - 300,))
            db.execute("DELETE FROM usage WHERE created<?", (now - 90 * DAY,))
        return deleted

    def get_setting(self, key, default=None):
        with self.db() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.db() as db:
            db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))

    def source(self, title, body):
        self.cleanup()
        fingerprint = hashlib.sha256((title + "\0" + body).encode()).hexdigest()
        now = self.clock()
        with self.db() as db:
            db.execute("INSERT OR IGNORE INTO sources VALUES (?,?,?,?,?,?)",
                       (uuid.uuid4().hex, fingerprint, title, body, now, now + 30 * DAY))
            return dict(db.execute("SELECT * FROM sources WHERE fingerprint=?", (fingerprint,)).fetchone())

    def get_source(self, source_id):
        self.cleanup()
        with self.db() as db:
            row = db.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
        if not row:
            raise AppError("原文不存在或已超过保留期限，请重新导入。", 404)
        return dict(row)

    def save_result(self, source_id, kind, payload, provider):
        source = self.get_source(source_id)
        result_id = uuid.uuid4().hex
        with self.db() as db:
            db.execute("INSERT INTO results VALUES (?,?,?,?,?,?,?)", (
                result_id, source_id, kind, json.dumps(payload, ensure_ascii=False),
                provider, self.clock(), source["expires"],
            ))
        return result_id

    def history(self):
        self.cleanup()
        with self.db() as db:
            return [dict(r) for r in db.execute("""
              SELECT s.id,s.title,s.created,s.expires,
                (SELECT count(*) FROM results r WHERE r.source_id=s.id) AS result_count
              FROM sources s ORDER BY s.created DESC LIMIT 30""")]

    def details(self, source_id):
        source = self.get_source(source_id)
        with self.db() as db:
            source["results"] = [dict(r) for r in db.execute(
                "SELECT * FROM results WHERE source_id=? ORDER BY created", (source_id,))]
        for result in source["results"]:
            result["payload"] = json.loads(result["payload"])
        return source

    def delete_source(self, source_id):
        with self.db() as db:
            db.execute("DELETE FROM sources WHERE id=?", (source_id,))

    def voice(self):
        with self.db() as db:
            row = db.execute("SELECT * FROM voice_versions ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else {"id": 0, "rules": "", "created": None}

    def save_voice(self, rules):
        with self.db() as db:
            db.execute("INSERT INTO voice_versions(rules,created) VALUES (?,?)", (rules, self.clock()))
        return self.voice()

    def wechat_bindings(self):
        with self.db() as db:
            return [{**dict(row), "verified": False} for row in db.execute(
                "SELECT * FROM wechat_bindings ORDER BY created,id")]

    def add_wechat_binding(self, name, kind):
        name = name.strip()
        if not name or any(ord(c) < 32 for c in name) or kind not in {"contact", "group"}:
            raise AppError("请填写完整会话名称，并选择联系人或群聊。")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM wechat_bindings WHERE name=?", (name,)).fetchone():
                raise AppError("该名称已经在测试名单中；尚未核验实际微信会话。", 409)
            if db.execute("SELECT count(*) FROM wechat_bindings").fetchone()[0] >= 5:
                raise AppError("验证阶段最多登记 5 个测试会话。", 409)
            binding_id = uuid.uuid4().hex
            db.execute("INSERT INTO wechat_bindings VALUES (?,?,?,?)", (binding_id, name, kind, self.clock()))
        return {"id": binding_id, "name": name, "kind": kind, "verified": False}

    def remove_wechat_binding(self, binding_id):
        with self.db() as db:
            db.execute("DELETE FROM wechat_bindings WHERE id=?", (binding_id,))

    def month(self):
        return datetime.fromtimestamp(self.clock(), ZoneInfo("Asia/Shanghai")).strftime("%Y-%m")

    def usage(self):
        with self.db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT provider,sum(amount) AS amount,count(*) AS calls FROM usage WHERE month=? GROUP BY provider",
                (self.month(),))]
        limit = self.get_setting("budget", 20.0)
        total = sum(r["amount"] for r in rows) / 1_000_000
        return {"month": self.month(), "total": total, "limit": limit,
                "warning": total >= limit * .8, "providers": rows}

    def reserve(self, provider, kind, amount):
        reservation = uuid.uuid4().hex
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            limit = db.execute("SELECT value FROM settings WHERE key='budget'").fetchone()
            limit_micro = round(float(json.loads(limit[0]) if limit else 20) * 1_000_000)
            spent = db.execute("SELECT coalesce(sum(amount),0) FROM usage WHERE month=?", (self.month(),)).fetchone()[0]
            if spent + amount > limit_micro:
                raise AppError("本月预算不足以预留本次调用费用。请调整预算或下月再试。", 409)
            db.execute("INSERT INTO usage VALUES (?,?,?,?,?,?,NULL,NULL,?)",
                       (reservation, self.month(), provider, kind, amount, "reserved", self.clock()))
        return reservation

    def settle(self, reservation, amount=None, input_tokens=None, output_tokens=None):
        with self.db() as db:
            if amount is None:
                db.execute("UPDATE usage SET status='uncertain' WHERE id=?", (reservation,))
            else:
                db.execute("UPDATE usage SET amount=?,status='estimated',input_tokens=?,output_tokens=? WHERE id=?",
                           (amount, input_tokens, output_tokens, reservation))
