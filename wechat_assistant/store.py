"""Expiring summary sources, legacy-compatible storage, and cost reservations."""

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


def cleanup_legacy_bot_content(path: Path, now: float):
    """Expire old content without restoring a bot or creating its database."""
    if not path.is_file():
        return 0
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=10)
    try:
        db.execute("PRAGMA secure_delete=ON")
        with db:
            return db.execute("DELETE FROM events WHERE expires<=?", (now,)).rowcount
    finally:
        db.close()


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
            CREATE TABLE IF NOT EXISTS trace_sources (
              source_id TEXT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE, origin TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS trace_receipts (
              identity TEXT PRIMARY KEY, first_seen REAL NOT NULL, expires REAL NOT NULL, digest TEXT);
            """)
            if "digest" not in {row[1] for row in db.execute("PRAGMA table_info(trace_receipts)")}:
                db.execute("ALTER TABLE trace_receipts ADD COLUMN digest TEXT")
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
            db.execute("DELETE FROM trace_receipts WHERE expires<=?", (now,))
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
            if db.execute("""SELECT 1 FROM sources s JOIN trace_sources t ON t.source_id=s.id
                             WHERE s.body=? LIMIT 1""", (body,)).fetchone():
                raise AppError("这段文字属于已保存的迹忆预览，请从原记录核对后处理，不能作为新原文导入。", 409)
            db.execute("INSERT OR IGNORE INTO sources VALUES (?,?,?,?,?,?)",
                       (uuid.uuid4().hex, fingerprint, title, body, now, now + 30 * DAY))
            return dict(db.execute("SELECT * FROM sources WHERE fingerprint=?", (fingerprint,)).fetchone())

    def get_source(self, source_id):
        self.cleanup()
        with self.db() as db:
            row = db.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()
            origin = db.execute("SELECT origin FROM trace_sources WHERE source_id=?", (source_id,)).fetchone()
        if not row:
            raise AppError("原文不存在或已超过保留期限，请重新导入。", 404)
        return {**dict(row), **({"origin": json.loads(origin[0])} if origin else {})}

    def trace_preview(self, scope_digest, name, batch):
        """Keep distinct message IDs, reuse snapshots, inherit earliest receipt expiry."""
        self.cleanup()
        messages = batch["messages"]
        if not messages:
            return {"source": None, "count": 0, "new_count": 0, "known_count": 0,
                    "at_limit": False, "name": name, "start": batch["start"], "end": batch["end"]}
        now = self.clock()
        lines, refs = [], []
        for index, message in enumerate(messages, 1):
            local_time = datetime.fromtimestamp(message["timestamp"] / 1000, ZoneInfo("Asia/Shanghai"))
            # One display line per message; the original opaque reference remains in local metadata.
            sender = " ".join(message["sender"].splitlines())
            text = " ⏎ ".join(message["text"].splitlines())
            lines.append(f"{local_time:%Y-%m-%d %H:%M:%S} {sender}：{text}")
            refs.append({"line": index, "reference": message["ref"], "timestamp": message["timestamp"],
                         "sender": message["sender"], "direction": message["direction"]})
        body = "\n".join(lines)
        if len(body) > 16000:
            raise AppError("这 20 条消息文字过长，超过单次原文上限；本次没有保存或截断原文。", 413)
        fingerprint = self.trace_fingerprint(scope_digest, messages)
        origin = {"kind": "tracememo", "scope_digest": scope_digest,
                  "account_verification": "user_attested", "account_label": "小号试验",
                  "name": name, "start": batch["start"], "end": batch["end"],
                  "at_limit": batch["at_limit"], "messages": refs}
        new_count, expires = 0, now + 30 * DAY
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            for message, line in zip(messages, lines):
                identity = hashlib.sha256((scope_digest + "\0" + message["ref"]).encode()).hexdigest()
                digest = self.trace_digest(message["timestamp"], message["direction"], line)
                receipt = db.execute("SELECT expires,digest FROM trace_receipts WHERE identity=?", (identity,)).fetchone()
                if receipt:
                    previous = receipt["digest"] or self.legacy_trace_digest(db, scope_digest, name, message["ref"])
                    if previous != digest:
                        raise AppError("已读消息的引用与保存正文不一致，或旧记录无法核验；已停止并保留原预览。", 409)
                    db.execute("UPDATE trace_receipts SET digest=? WHERE identity=? AND digest IS NULL", (digest, identity))
                else:
                    db.execute("INSERT INTO trace_receipts VALUES (?,?,?,?)", (identity, now, now + 30 * DAY, digest))
                    new_count += 1
                    receipt = {"expires": now + 30 * DAY}
                expires = min(expires, receipt["expires"])
            existing = db.execute("SELECT id,expires FROM sources WHERE fingerprint=?", (fingerprint,)).fetchone()
            source_id = existing["id"] if existing else uuid.uuid4().hex
            if existing:
                expires = min(expires, existing["expires"])
                db.execute("UPDATE sources SET expires=? WHERE id=?", (expires, source_id))
                db.execute("UPDATE results SET expires=min(expires,?) WHERE source_id=?", (expires, source_id))
            else:
                db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?)", (source_id, fingerprint, name, body, now, expires))
                db.execute("INSERT INTO trace_sources VALUES (?,?)", (source_id, json.dumps(origin, ensure_ascii=False)))
        return {"source": self.get_source(source_id), "name": name, "count": len(messages),
                "new_count": new_count, "known_count": len(messages) - new_count,
                "at_limit": batch["at_limit"], "start": batch["start"], "end": batch["end"]}

    @staticmethod
    def trace_digest(timestamp, direction, line):
        return hashlib.sha256(json.dumps([timestamp, direction, line], ensure_ascii=False).encode()).hexdigest()

    @staticmethod
    def trace_fingerprint(scope_digest, messages):
        return hashlib.sha256(("tracememo\0" + scope_digest + json.dumps(messages, ensure_ascii=False,
                              sort_keys=True)).encode()).hexdigest()

    def legacy_scope_matches(self, scope_digest, row, origin):
        if origin.get("scope_digest"):
            return origin["scope_digest"] == scope_digest
        # Old snapshots have no explicit scope. Reconstruct the full message batch
        # and require its original scope-bound fingerprint; a matching name/ref is insufficient.
        try:
            lines, reconstructed = row["body"].splitlines(), []
            for ref in origin["messages"]:
                timestamp = datetime.fromtimestamp(ref["timestamp"] / 1000, ZoneInfo("Asia/Shanghai"))
                sender = " ".join(ref["sender"].splitlines())
                prefix = f"{timestamp:%Y-%m-%d %H:%M:%S} {sender}："
                line = lines[ref["line"] - 1]
                if not line.startswith(prefix):
                    return False
                reconstructed.append({"ref": ref["reference"], "timestamp": ref["timestamp"],
                                      "sender": ref["sender"], "direction": ref["direction"],
                                      "text": line[len(prefix):]})
            for separator in (" ⏎ ", "\n", "\r\n"):
                candidate = [{**m, "text": m["text"].replace(" ⏎ ", separator)} for m in reconstructed]
                if self.trace_fingerprint(scope_digest, candidate) == row["fingerprint"]:
                    return True
        except (ValueError, KeyError, TypeError, IndexError):
            pass
        return False

    def legacy_trace_digest(self, db, scope_digest, name, reference):
        """Upgrade early trial receipts only when an unambiguous saved line proves its content."""
        digests = set()
        for row in db.execute("""SELECT s.body,s.fingerprint,t.origin FROM sources s JOIN trace_sources t ON t.source_id=s.id
                                 WHERE json_extract(t.origin,'$.name')=?""", (name,)):
            origin = json.loads(row["origin"])
            if not self.legacy_scope_matches(scope_digest, row, origin):
                continue
            lines = row["body"].splitlines()
            for ref in origin["messages"]:
                if ref["reference"] == reference and 1 <= ref["line"] <= len(lines):
                    digests.add(self.trace_digest(ref["timestamp"], ref["direction"], lines[ref["line"] - 1]))
        return next(iter(digests)) if len(digests) == 1 else None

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
                (SELECT count(*) FROM results r WHERE r.source_id=s.id AND r.kind='summary') AS result_count
              FROM sources s WHERE NOT EXISTS (SELECT 1 FROM results r WHERE r.source_id=s.id)
                OR EXISTS (SELECT 1 FROM results r WHERE r.source_id=s.id AND r.kind='summary')
              ORDER BY s.created DESC LIMIT 30""")]

    def details(self, source_id):
        source = self.get_source(source_id)
        with self.db() as db:
            source["results"] = [dict(r) for r in db.execute(
                "SELECT * FROM results WHERE source_id=? AND kind='summary' ORDER BY created", (source_id,))]
        for result in source["results"]:
            result["payload"] = json.loads(result["payload"])
        return source

    def delete_source(self, source_id):
        with self.db() as db:
            db.execute("DELETE FROM sources WHERE id=?", (source_id,))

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
