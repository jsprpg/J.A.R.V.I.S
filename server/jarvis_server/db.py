"""Stockage SQLite : conversations, consommation de tokens, évènements, rapports."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date, datetime, timedelta
from typing import Any

from .config import DATA_DIR

DB_PATH = DATA_DIR / "jarvis.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    day TEXT NOT NULL,
    source TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    conversation_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_usage_day ON usage(day);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    day TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    source TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
CREATE INDEX IF NOT EXISTS idx_messages_day ON messages(day);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    day TEXT NOT NULL,
    level TEXT NOT NULL,
    source TEXT NOT NULL,
    message TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_day ON events(day);

CREATE TABLE IF NOT EXISTS mail_cache (
    account TEXT NOT NULL,
    id TEXT NOT NULL,
    ts INTEGER NOT NULL,
    sender TEXT NOT NULL,
    subject TEXT NOT NULL,
    snippet TEXT NOT NULL,
    labels TEXT NOT NULL,
    newsletter INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (account, id)
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    progress REAL NOT NULL DEFAULT 0,
    detail TEXT NOT NULL DEFAULT '',
    result TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    finished TEXT
);

CREATE TABLE IF NOT EXISTS digest_mails (
    integ TEXT NOT NULL,
    id TEXT NOT NULL,
    period TEXT NOT NULL,
    ts INTEGER NOT NULL,
    sender TEXT NOT NULL,
    reply_to TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL,
    snippet TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    suspect INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    reply TEXT NOT NULL DEFAULT '',
    link TEXT NOT NULL DEFAULT '',
    thread_id TEXT NOT NULL DEFAULT '',
    msgid TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    PRIMARY KEY (integ, id)
);
CREATE INDEX IF NOT EXISTS idx_digest_mails_period ON digest_mails(period, ts);

CREATE TABLE IF NOT EXISTS digests (
    period TEXT PRIMARY KEY,
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    summary TEXT NOT NULL,
    content TEXT NOT NULL,
    stats TEXT NOT NULL,
    final INTEGER NOT NULL DEFAULT 0,
    sent_at TEXT
);

CREATE TABLE IF NOT EXISTS files (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    ext TEXT NOT NULL DEFAULT '',
    mime TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT '',
    size INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'upload',
    origin TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    progress REAL NOT NULL DEFAULT 0,
    detail TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    updated TEXT NOT NULL,
    chars INTEGER NOT NULL DEFAULT 0,
    meta TEXT NOT NULL DEFAULT '{}',
    summary TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    kept INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_files_origin ON files(origin);

CREATE TABLE IF NOT EXISTS file_chunks (
    file_id TEXT NOT NULL,
    idx INTEGER NOT NULL,
    loc TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    emb BLOB,
    PRIMARY KEY (file_id, idx)
);

CREATE TABLE IF NOT EXISTS conv_files (
    conversation_id TEXT NOT NULL,
    file_id TEXT NOT NULL,
    added TEXT NOT NULL,
    PRIMARY KEY (conversation_id, file_id)
);

CREATE TABLE IF NOT EXISTS reports (
    day TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    content TEXT NOT NULL,
    stats TEXT NOT NULL
);
"""


def _now() -> datetime:
    return datetime.now()


class Database:
    def __init__(self, path=DB_PATH):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def _exec(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def _all(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    # ----- tokens -----------------------------------------------------------------
    def record_usage(self, source: str, model: str, prompt_tokens: int, completion_tokens: int,
                     duration_ms: int, conversation_id: str | None = None) -> None:
        now = _now()
        self._exec(
            "INSERT INTO usage(ts, day, source, model, prompt_tokens, completion_tokens, duration_ms, conversation_id)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (now.isoformat(timespec="seconds"), now.date().isoformat(), source, model,
             int(prompt_tokens or 0), int(completion_tokens or 0), int(duration_ms or 0), conversation_id),
        )

    def usage_for_day(self, day: str) -> dict[str, Any]:
        total = self._all(
            "SELECT COUNT(*) AS requests, COALESCE(SUM(prompt_tokens),0) AS prompt_tokens,"
            " COALESCE(SUM(completion_tokens),0) AS completion_tokens,"
            " COALESCE(AVG(duration_ms),0) AS avg_ms FROM usage WHERE day=?", (day,))[0]
        total["total_tokens"] = total["prompt_tokens"] + total["completion_tokens"]
        total["avg_ms"] = int(total["avg_ms"])
        by_source = self._all(
            "SELECT source, COUNT(*) AS requests, SUM(prompt_tokens) AS prompt_tokens,"
            " SUM(completion_tokens) AS completion_tokens FROM usage WHERE day=? GROUP BY source"
            " ORDER BY SUM(prompt_tokens+completion_tokens) DESC", (day,))
        by_model = self._all(
            "SELECT model, COUNT(*) AS requests, SUM(prompt_tokens) AS prompt_tokens,"
            " SUM(completion_tokens) AS completion_tokens FROM usage WHERE day=? GROUP BY model"
            " ORDER BY SUM(prompt_tokens+completion_tokens) DESC", (day,))
        by_hour = self._all(
            "SELECT CAST(substr(ts, 12, 2) AS INTEGER) AS hour, SUM(prompt_tokens+completion_tokens) AS tokens"
            " FROM usage WHERE day=? GROUP BY hour ORDER BY hour", (day,))
        return {"day": day, **total, "by_source": by_source, "by_model": by_model, "by_hour": by_hour}

    def usage_series(self, days: int = 14) -> list[dict[str, Any]]:
        start = (date.today() - timedelta(days=days - 1)).isoformat()
        rows = {r["day"]: r for r in self._all(
            "SELECT day, COUNT(*) AS requests, SUM(prompt_tokens) AS prompt_tokens,"
            " SUM(completion_tokens) AS completion_tokens FROM usage WHERE day>=? GROUP BY day", (start,))}
        out = []
        for i in range(days):
            d = (date.today() - timedelta(days=days - 1 - i)).isoformat()
            r = rows.get(d, {})
            out.append({
                "day": d,
                "requests": r.get("requests", 0) or 0,
                "prompt_tokens": r.get("prompt_tokens", 0) or 0,
                "completion_tokens": r.get("completion_tokens", 0) or 0,
            })
        return out

    def usage_totals(self) -> dict[str, Any]:
        r = self._all("SELECT COUNT(*) AS requests, COALESCE(SUM(prompt_tokens),0) AS prompt_tokens,"
                      " COALESCE(SUM(completion_tokens),0) AS completion_tokens FROM usage")[0]
        r["total_tokens"] = r["prompt_tokens"] + r["completion_tokens"]
        return r

    # ----- messages ---------------------------------------------------------------
    def add_message(self, conversation_id: str, source: str, role: str, content: str) -> None:
        now = _now()
        self._exec(
            "INSERT INTO messages(ts, day, conversation_id, source, role, content) VALUES (?,?,?,?,?,?)",
            (now.isoformat(timespec="seconds"), now.date().isoformat(), conversation_id, source, role, content),
        )

    def history(self, conversation_id: str, limit: int = 20) -> list[dict[str, Any]]:
        rows = self._all(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
            (conversation_id, limit))
        return list(reversed(rows))

    def count_messages(self, conversation_id: str) -> int:
        rows = self._all("SELECT COUNT(*) AS n FROM messages WHERE conversation_id=?", (conversation_id,))
        return int(rows[0]["n"]) if rows else 0

    def messages_for_day(self, day: str) -> list[dict[str, Any]]:
        return self._all("SELECT ts, conversation_id, source, role, content FROM messages WHERE day=? ORDER BY id",
                         (day,))

    def conversations(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._all(
            "SELECT conversation_id, source, MIN(ts) AS started, MAX(ts) AS last, COUNT(*) AS messages,"
            " (SELECT content FROM messages m2 WHERE m2.conversation_id=m.conversation_id AND role='user'"
            "  ORDER BY id LIMIT 1) AS first_message"
            " FROM messages m GROUP BY conversation_id ORDER BY MAX(id) DESC LIMIT ?", (limit,))

    def conversation(self, conversation_id: str) -> list[dict[str, Any]]:
        return self._all("SELECT ts, source, role, content FROM messages WHERE conversation_id=? ORDER BY id",
                         (conversation_id,))

    def delete_conversation(self, conversation_id: str) -> None:
        self._exec("DELETE FROM messages WHERE conversation_id=?", (conversation_id,))

    # ----- évènements -------------------------------------------------------------
    def log(self, source: str, message: str, level: str = "info") -> None:
        now = _now()
        self._exec("INSERT INTO events(ts, day, level, source, message) VALUES (?,?,?,?,?)",
                   (now.isoformat(timespec="seconds"), now.date().isoformat(), level, source, message[:2000]))

    def events(self, limit: int = 200, day: str | None = None) -> list[dict[str, Any]]:
        if day:
            return self._all("SELECT * FROM events WHERE day=? ORDER BY id DESC LIMIT ?", (day, limit))
        return self._all("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))

    # ----- cache des e-mails (analyses en masse) -----------------------------------
    def mail_cache_known(self, account: str, ids: list[str]) -> set[str]:
        known: set[str] = set()
        for i in range(0, len(ids), 900):
            part = ids[i:i + 900]
            rows = self._all(f"SELECT id FROM mail_cache WHERE account=? AND id IN ({','.join('?' * len(part))})",
                             (account, *part))
            known.update(r["id"] for r in rows)
        return known

    def mail_cache_put(self, account: str, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self._lock:
            self.conn.executemany(
                "INSERT OR REPLACE INTO mail_cache(account, id, ts, sender, subject, snippet, labels, newsletter)"
                " VALUES (?,?,?,?,?,?,?,?)",
                [(account, r["id"], r["ts"], r["sender"], r["subject"], r["snippet"], r["labels"], r["newsletter"])
                 for r in rows])
            self.conn.commit()

    def mail_cache_get(self, account: str, ids: list[str]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for i in range(0, len(ids), 900):
            part = ids[i:i + 900]
            out += self._all(f"SELECT * FROM mail_cache WHERE account=? AND id IN ({','.join('?' * len(part))})",
                             (account, *part))
        return sorted(out, key=lambda r: r["ts"], reverse=True)

    def mail_cache_count(self, account: str) -> int:
        return self._all("SELECT COUNT(*) AS n FROM mail_cache WHERE account=?", (account,))[0]["n"]

    # ----- tâches de fond -------------------------------------------------------------
    def job_save(self, job: dict[str, Any]) -> None:
        self._exec("INSERT OR REPLACE INTO jobs(id, kind, title, status, progress, detail, result, created, finished)"
                   " VALUES (?,?,?,?,?,?,?,?,?)",
                   (job["id"], job["kind"], job["title"], job["status"], job["progress"], job["detail"],
                    job["result"], job["created"], job.get("finished")))

    def jobs(self, limit: int = 30) -> list[dict[str, Any]]:
        return self._all("SELECT * FROM jobs ORDER BY created DESC LIMIT ?", (limit,))

    def job(self, job_id: str) -> dict[str, Any] | None:
        rows = self._all("SELECT * FROM jobs WHERE id=?", (job_id,))
        return rows[0] if rows else None

    # ----- rapport des e-mails ------------------------------------------------------------
    DIGEST_COLS = ("integ", "id", "period", "ts", "sender", "reply_to", "subject", "snippet", "category", "suspect",
                   "reason", "summary", "reply", "link", "thread_id", "msgid", "created")

    def digest_known(self, integ: str, start: int, end: int) -> set[str]:
        return {r["id"] for r in self._all("SELECT id FROM digest_mails WHERE integ=? AND ts>=? AND ts<?",
                                           (integ, start, end))}

    def digest_put(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        cols = self.DIGEST_COLS
        with self._lock:
            self.conn.executemany(
                f"INSERT OR REPLACE INTO digest_mails({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                [tuple(r[c] for c in cols) for r in rows])
            self.conn.commit()

    def digest_items(self, period: str) -> list[dict[str, Any]]:
        return self._all("SELECT * FROM digest_mails WHERE period=? ORDER BY ts DESC", (period,))

    def digest_item(self, integ: str, mail_id: str) -> dict[str, Any] | None:
        rows = self._all("SELECT * FROM digest_mails WHERE integ=? AND id=?", (integ, mail_id))
        return rows[0] if rows else None

    def digest_llm_count(self, period: str) -> int:
        return self._all("SELECT COUNT(*) AS n FROM digest_mails WHERE period=? AND reason NOT IN "
                         "('Classé comme spam', 'Publicité (onglet Promotions)', 'Non trié par l''IA')",
                         (period,))[0]["n"]

    def digest_save(self, period: str, start: str, end: str, summary: str, content: str,
                    stats: dict[str, Any], final: bool) -> None:
        self._exec("INSERT INTO digests(period, start, end, updated_at, summary, content, stats, final)"
                   " VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(period) DO UPDATE SET start=excluded.start,"
                   " end=excluded.end, updated_at=excluded.updated_at, summary=excluded.summary,"
                   " content=excluded.content, stats=excluded.stats, final=MAX(final, excluded.final)",
                   (period, start, end, _now().isoformat(timespec="seconds"), summary, content,
                    json.dumps(stats, ensure_ascii=False), int(final)))

    def digest(self, period: str) -> dict[str, Any] | None:
        rows = self._all("SELECT * FROM digests WHERE period=?", (period,))
        if not rows:
            return None
        r = rows[0]
        r["stats"] = json.loads(r["stats"])
        return r

    def digests(self, limit: int = 60) -> list[dict[str, Any]]:
        rows = self._all("SELECT period, start, end, updated_at, stats, final, sent_at FROM digests"
                         " ORDER BY period DESC LIMIT ?", (limit,))
        for r in rows:
            r["stats"] = json.loads(r["stats"])
        return rows

    def digest_mark_sent(self, period: str, when: str) -> None:
        self._exec("UPDATE digests SET sent_at=? WHERE period=?", (when, period))

    # ----- fichiers lus ------------------------------------------------------------
    FILE_FIELDS = {"name", "ext", "mime", "kind", "size", "source", "origin", "status", "progress", "detail",
                   "chars", "meta", "summary", "content", "kept"}
    FILE_LIST = ("id, name, ext, mime, kind, size, source, origin, status, progress, detail, created, updated, "
                 "chars, meta, summary, kept")

    def file_create(self, row: dict[str, Any]) -> None:
        cols = list(row)
        self._exec(f"INSERT INTO files({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                   tuple(row[c] for c in cols))

    def file_update(self, fid: str, **fields: Any) -> None:
        fields = {k: v for k, v in fields.items() if k in self.FILE_FIELDS}
        if not fields:
            return
        fields["updated"] = _now().isoformat(timespec="seconds")
        self._exec(f"UPDATE files SET {', '.join(f'{k}=?' for k in fields)} WHERE id=?",
                   (*fields.values(), fid))

    def file(self, fid: str) -> dict[str, Any] | None:
        rows = self._all("SELECT * FROM files WHERE id=?", (fid,))
        return rows[0] if rows else None

    def files(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._all(f"SELECT {self.FILE_LIST} FROM files ORDER BY created DESC LIMIT ?", (limit,))

    def file_by_origin(self, origin: str) -> dict[str, Any] | None:
        rows = self._all(f"SELECT {self.FILE_LIST} FROM files WHERE origin=? AND status!='erreur' "
                         "ORDER BY created DESC LIMIT 1", (origin,))
        return rows[0] if rows else None

    def file_delete(self, fid: str) -> None:
        with self._lock:
            for table, col in (("file_chunks", "file_id"), ("conv_files", "file_id"), ("files", "id")):
                self.conn.execute(f"DELETE FROM {table} WHERE {col}=?", (fid,))
            self.conn.commit()

    def file_chunks_put(self, fid: str, rows: list[tuple[int, str, str, bytes | None]]) -> None:
        with self._lock:
            self.conn.execute("DELETE FROM file_chunks WHERE file_id=?", (fid,))
            self.conn.executemany("INSERT INTO file_chunks(file_id, idx, loc, text, emb) VALUES (?,?,?,?,?)",
                                  [(fid, *r) for r in rows])
            self.conn.commit()

    def file_chunks(self, ids: list[str] | None = None) -> list[dict[str, Any]]:
        if ids:
            marks = ",".join("?" * len(ids))
            return self._all(f"SELECT * FROM file_chunks WHERE file_id IN ({marks}) ORDER BY file_id, idx",
                             tuple(ids))
        return self._all("SELECT c.* FROM file_chunks c JOIN files f ON f.id=c.file_id WHERE f.status='prêt' "
                         "ORDER BY f.created DESC, c.idx LIMIT 50000")

    def link_files(self, conversation_id: str, ids: list[str]) -> None:
        with self._lock:
            self.conn.executemany("INSERT OR IGNORE INTO conv_files(conversation_id, file_id, added) "
                                  "VALUES (?,?,?)", [(conversation_id, i, _now().isoformat(timespec="seconds"))
                                                     for i in ids])
            self.conn.commit()

    def conv_files(self, conversation_id: str) -> list[str]:
        return [r["file_id"] for r in self._all(
            "SELECT c.file_id FROM conv_files c JOIN files f ON f.id=c.file_id WHERE c.conversation_id=? "
            "ORDER BY c.added", (conversation_id,))]

    # ----- rapports ---------------------------------------------------------------
    def save_report(self, day: str, content: str, stats: dict[str, Any]) -> None:
        self._exec("INSERT OR REPLACE INTO reports(day, created_at, content, stats) VALUES (?,?,?,?)",
                   (day, _now().isoformat(timespec="seconds"), content, json.dumps(stats, ensure_ascii=False)))

    def report(self, day: str) -> dict[str, Any] | None:
        rows = self._all("SELECT * FROM reports WHERE day=?", (day,))
        if not rows:
            return None
        r = rows[0]
        r["stats"] = json.loads(r["stats"])
        return r

    def reports(self, limit: int = 90) -> list[dict[str, Any]]:
        rows = self._all("SELECT day, created_at, stats FROM reports ORDER BY day DESC LIMIT ?", (limit,))
        for r in rows:
            r["stats"] = json.loads(r["stats"])
        return rows


db = Database()
