"""База данных SQLite через aiosqlite. Все запросы async.

Одно соединение на процесс: aiosqlite сериализует обращения, этого достаточно.
"""

import json
import secrets
import sqlite3
import string
from datetime import datetime, timedelta, timezone

import aiosqlite

import config
from config import DB_PATH

_conn: aiosqlite.Connection | None = None


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso(value) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id         INTEGER UNIQUE NOT NULL,
    username      TEXT NULL,
    first_name    TEXT NULL,
    link_code     TEXT UNIQUE NOT NULL,
    ref_code      TEXT UNIQUE NOT NULL,
    ref_by        INTEGER NULL,
    premium_until DATETIME NULL,
    reveal_day    DATE NULL,
    reveal_left   INTEGER DEFAULT 0,
    accept_msgs   BOOLEAN DEFAULT 1,
    notifications BOOLEAN DEFAULT 1,
    auto_reply    TEXT NULL,
    lang          TEXT DEFAULT 'ru',
    is_banned     BOOLEAN DEFAULT 0,
    last_seen     DATETIME NULL,
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS threads (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id      INTEGER NOT NULL,
    sender_id     INTEGER NOT NULL,
    alias_number  INTEGER NOT NULL,
    is_blocked    BOOLEAN DEFAULT 0,
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_msg_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(owner_id, sender_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id     INTEGER NOT NULL,
    from_id       INTEGER NOT NULL,
    text          TEXT NULL,
    media_type    TEXT NULL,
    media_file_id TEXT NULL,
    is_read       BOOLEAN DEFAULT 0,
    is_revealed   BOOLEAN DEFAULT 0,
    revealed_by   INTEGER NULL,
    revealed_at   DATETIME NULL,
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    amount     INTEGER NOT NULL,
    type       TEXT NOT NULL,
    ref_id     INTEGER NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS blocks (
    owner_id   INTEGER NOT NULL,
    sender_id  INTEGER NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (owner_id, sender_id)
);

CREATE TABLE IF NOT EXISTS reports (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id  INTEGER NOT NULL,
    reporter_id INTEGER NOT NULL,
    reason      TEXT NOT NULL,
    status      TEXT DEFAULT 'open',
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bans (
    tg_id      INTEGER PRIMARY KEY,
    reason     TEXT,
    until      DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ads (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    text       TEXT,
    url        TEXT,
    is_active  BOOLEAN DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings_kv (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS admin_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    admin_id   INTEGER,
    action     TEXT,
    payload    TEXT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_tg ON users(tg_id);
CREATE INDEX IF NOT EXISTS idx_users_link ON users(link_code);
CREATE INDEX IF NOT EXISTS idx_users_ref ON users(ref_code);
CREATE INDEX IF NOT EXISTS idx_threads_owner ON threads(owner_id, last_msg_at);
CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id, created_at);
CREATE INDEX IF NOT EXISTS idx_messages_from ON messages(from_id, created_at);
CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status);
"""


async def init_db() -> None:
    global _conn
    _conn = await aiosqlite.connect(DB_PATH)
    _conn.row_factory = aiosqlite.Row
    await _conn.execute("PRAGMA journal_mode=WAL")
    await _conn.executescript(SCHEMA)
    await _conn.commit()


async def close_db() -> None:
    global _conn
    if _conn is not None:
        await _conn.close()
        _conn = None


def c() -> aiosqlite.Connection:
    if _conn is None:
        raise RuntimeError("init_db() не вызван")
    return _conn


# ---------------------------------------------------------------- коды

_ALPHABET = string.ascii_lowercase + string.digits


def _code(length: int = 8) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


async def _unique_code(column: str) -> str:
    while True:
        code = _code(8)
        cur = await c().execute(f"SELECT 1 FROM users WHERE {column} = ?", (code,))
        if await cur.fetchone() is None:
            return code


# ---------------------------------------------------------------- users

async def get_user(tg_id: int) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
    return await cur.fetchone()


async def get_user_by_id(user_id: int) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM users WHERE id = ?", (user_id,))
    return await cur.fetchone()


# tg_id — это users.tg_id, тот же поиск, что и get_user
get_user_by_tg_id = get_user


async def get_user_by_link_code(code: str) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM users WHERE link_code = ?", (code,))
    return await cur.fetchone()


async def get_user_by_ref_code(code: str) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM users WHERE ref_code = ?", (code,))
    return await cur.fetchone()


async def create_user(tg_id: int, username: str | None, first_name: str | None) -> aiosqlite.Row:
    link_code = await _unique_code("link_code")
    ref_code = await _unique_code("ref_code")
    now = utcnow().isoformat()
    await c().execute(
        "INSERT INTO users (tg_id, username, first_name, link_code, ref_code, last_seen) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (tg_id, username, first_name, link_code, ref_code, now),
    )
    await c().commit()
    return await get_user(tg_id)


async def update_profile(tg_id: int, username: str | None, first_name: str | None) -> None:
    await c().execute(
        "UPDATE users SET username = ?, first_name = ?, last_seen = ? WHERE tg_id = ?",
        (username, first_name, utcnow().isoformat(), tg_id),
    )
    await c().commit()


async def touch(tg_id: int) -> None:
    await c().execute("UPDATE users SET last_seen = ? WHERE tg_id = ?", (utcnow().isoformat(), tg_id))
    await c().commit()


async def set_ref_by(user_id: int, ref_tg_id: int) -> None:
    await c().execute("UPDATE users SET ref_by = ? WHERE id = ?", (ref_tg_id, user_id))
    await c().commit()


async def count_refs(ref_tg_id: int) -> int:
    cur = await c().execute("SELECT COUNT(*) FROM users WHERE ref_by = ?", (ref_tg_id,))
    return (await cur.fetchone())[0]


async def get_refs(ref_tg_id: int) -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT * FROM users WHERE ref_by = ? ORDER BY created_at DESC", (ref_tg_id,)
    )
    return list(await cur.fetchall())


async def add_premium_days(user_id: int, days: int, reset_reveals: bool = True) -> datetime:
    user = await get_user_by_id(user_id)
    now = utcnow()
    current = parse_iso(user["premium_until"]) if user else None
    base = current if current and current > now else now
    new_until = base + timedelta(days=days)
    if reset_reveals:
        reveals = get_setting_sync("premium_reveals_per_day")
        try:
            left = int(reveals) if reveals else config.PREMIUM_REVEALS_PER_DAY
        except ValueError:
            left = config.PREMIUM_REVEALS_PER_DAY
        await c().execute(
            "UPDATE users SET premium_until = ?, reveal_day = ?, reveal_left = ? WHERE id = ?",
            (new_until.isoformat(), now.date().isoformat(), left, user_id),
        )
    else:
        await c().execute(
            "UPDATE users SET premium_until = ? WHERE id = ?", (new_until.isoformat(), user_id)
        )
    await c().commit()
    return new_until


async def revoke_premium(user_id: int) -> None:
    await c().execute("UPDATE users SET premium_until = NULL WHERE id = ?", (user_id,))
    await c().commit()


async def refresh_reveals(user_id: int) -> aiosqlite.Row | None:
    user = await get_user_by_id(user_id)
    if user is None:
        return None
    today = utcnow().date().isoformat()
    if user["reveal_day"] != today:
        from utils import has_premium

        reveals = get_setting_sync("premium_reveals_per_day")
        try:
            per_day = int(reveals) if reveals else config.PREMIUM_REVEALS_PER_DAY
        except ValueError:
            per_day = config.PREMIUM_REVEALS_PER_DAY
        left = per_day if has_premium(user) else 0
        await c().execute(
            "UPDATE users SET reveal_day = ?, reveal_left = ? WHERE id = ?", (today, left, user_id)
        )
        await c().commit()
        user = await get_user_by_id(user_id)
    return user


async def spend_reveal(user_id: int) -> None:
    await c().execute(
        "UPDATE users SET reveal_left = CASE WHEN reveal_left > 0 THEN reveal_left - 1 ELSE 0 END "
        "WHERE id = ?",
        (user_id,),
    )
    await c().commit()


async def set_reveal_left(user_id: int, value: int) -> None:
    await c().execute("UPDATE users SET reveal_left = ? WHERE id = ?", (value, user_id))
    await c().commit()


async def set_flag(user_id: int, field: str, value) -> None:
    assert field in {"accept_msgs", "notifications", "is_banned"}
    await c().execute(f"UPDATE users SET {field} = ? WHERE id = ?", (value, user_id))
    await c().commit()


async def set_auto_reply(user_id: int, text: str | None) -> None:
    await c().execute("UPDATE users SET auto_reply = ? WHERE id = ?", (text, user_id))
    await c().commit()


async def set_ban(tg_id: int, reason: str | None, until_iso: str | None) -> None:
    await c().execute(
        "INSERT OR REPLACE INTO bans (tg_id, reason, until) VALUES (?, ?, ?)",
        (tg_id, reason, until_iso),
    )
    await c().execute("UPDATE users SET is_banned = 1 WHERE tg_id = ?", (tg_id,))
    await c().commit()


async def remove_ban(tg_id: int) -> None:
    await c().execute("DELETE FROM bans WHERE tg_id = ?", (tg_id,))
    await c().execute("UPDATE users SET is_banned = 0 WHERE tg_id = ?", (tg_id,))
    await c().commit()


async def get_ban(tg_id: int) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM bans WHERE tg_id = ?", (tg_id,))
    ban = await cur.fetchone()
    if ban is None:
        return None
    until = parse_iso(ban["until"])
    if until and until <= utcnow():
        await remove_ban(tg_id)
        return None
    return ban


async def list_bans() -> list[aiosqlite.Row]:
    cur = await c().execute("SELECT * FROM bans ORDER BY created_at DESC")
    rows = list(await cur.fetchall())
    alive = []
    for ban in rows:
        until = parse_iso(ban["until"])
        if until and until <= utcnow():
            await remove_ban(ban["tg_id"])
            continue
        alive.append(ban)
    return alive


async def wipe_user(tg_id: int) -> None:
    user = await get_user(tg_id)
    if user is None:
        return
    await c().execute(
        "DELETE FROM reports WHERE reporter_id = ? OR message_id IN "
        "(SELECT m.id FROM messages m JOIN threads t ON t.id = m.thread_id "
        " WHERE t.owner_id = ? OR t.sender_id = ?)",
        (tg_id, tg_id, tg_id),
    )
    await c().execute(
        "DELETE FROM messages WHERE thread_id IN "
        "(SELECT id FROM threads WHERE owner_id = ? OR sender_id = ?)",
        (tg_id, tg_id),
    )
    await c().execute("DELETE FROM threads WHERE owner_id = ? OR sender_id = ?", (tg_id, tg_id))
    await c().execute("DELETE FROM blocks WHERE owner_id = ? OR sender_id = ?", (tg_id, tg_id))
    await c().execute(
        "UPDATE users SET link_code = ?, auto_reply = NULL, premium_until = NULL, "
        "reveal_left = 0, reveal_day = NULL WHERE tg_id = ?",
        (await _unique_code("link_code"), tg_id),
    )
    await c().commit()


async def all_user_ids(only_active: bool = True) -> list[int]:
    sql = "SELECT tg_id FROM users"
    if only_active:
        sql += " WHERE is_banned = 0"
    cur = await c().execute(sql)
    return [r[0] for r in await cur.fetchall()]


# ---------------------------------------------------------------- threads

async def get_or_create_thread(owner_id: int, sender_id: int) -> aiosqlite.Row:
    cur = await c().execute(
        "SELECT * FROM threads WHERE owner_id = ? AND sender_id = ?", (owner_id, sender_id)
    )
    thread = await cur.fetchone()
    if thread:
        return thread
    cur = await c().execute(
        "SELECT COALESCE(MAX(alias_number), 0) FROM threads WHERE owner_id = ?", (owner_id,)
    )
    alias = (await cur.fetchone())[0] + 1
    await c().execute(
        "INSERT INTO threads (owner_id, sender_id, alias_number) VALUES (?, ?, ?)",
        (owner_id, sender_id, alias),
    )
    await c().commit()
    cur = await c().execute(
        "SELECT * FROM threads WHERE owner_id = ? AND sender_id = ?", (owner_id, sender_id)
    )
    return await cur.fetchone()


async def get_thread(thread_id: int) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM threads WHERE id = ?", (thread_id,))
    return await cur.fetchone()


async def set_thread_blocked(thread_id: int, blocked: bool) -> None:
    await c().execute(
        "UPDATE threads SET is_blocked = ? WHERE id = ?", (1 if blocked else 0, thread_id)
    )
    await c().commit()


async def owner_threads(owner_tg_id: int, limit: int = 20, offset: int = 0) -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT t.*, "
        "(SELECT COUNT(*) FROM messages m WHERE m.thread_id = t.id AND m.is_read = 0 AND m.from_id != t.owner_id) AS unread "
        "FROM threads t WHERE t.owner_id = ? ORDER BY t.last_msg_at DESC LIMIT ? OFFSET ?",
        (owner_tg_id, limit, offset),
    )
    return list(await cur.fetchall())


async def sender_threads(sender_tg_id: int, limit: int = 20) -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT * FROM threads WHERE sender_id = ? ORDER BY last_msg_at DESC LIMIT ?",
        (sender_tg_id, limit),
    )
    return list(await cur.fetchall())


async def thread_messages(thread_id: int, limit: int = 5) -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT * FROM (SELECT * FROM messages WHERE thread_id = ? ORDER BY id DESC LIMIT ?) "
        "ORDER BY id ASC",
        (thread_id, limit),
    )
    return list(await cur.fetchall())


# ---------------------------------------------------------------- messages

async def add_message(
    thread_id: int,
    from_id: int,
    text: str | None = None,
    media_type: str | None = None,
    media_file_id: str | None = None,
) -> int:
    cur = await c().execute(
        "INSERT INTO messages (thread_id, from_id, text, media_type, media_file_id) "
        "VALUES (?, ?, ?, ?, ?)",
        (thread_id, from_id, text, media_type, media_file_id),
    )
    await c().execute(
        "UPDATE threads SET last_msg_at = CURRENT_TIMESTAMP WHERE id = ?", (thread_id,)
    )
    await c().commit()
    return cur.lastrowid


async def get_message(message_id: int) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM messages WHERE id = ?", (message_id,))
    return await cur.fetchone()


async def mark_revealed(message_id: int, by_tg_id: int) -> None:
    await c().execute(
        "UPDATE messages SET is_revealed = 1, revealed_by = ?, revealed_at = ? WHERE id = ?",
        (by_tg_id, utcnow().isoformat(), message_id),
    )
    await c().commit()


async def mark_thread_read(thread_id: int, owner_tg_id: int) -> None:
    await c().execute(
        "UPDATE messages SET is_read = 1 WHERE thread_id = ? AND from_id != ?",
        (thread_id, owner_tg_id),
    )
    await c().commit()


async def unread_count(thread_id: int, owner_tg_id: int) -> int:
    cur = await c().execute(
        "SELECT COUNT(*) FROM messages WHERE thread_id = ? AND is_read = 0 AND from_id != ?",
        (thread_id, owner_tg_id),
    )
    return (await cur.fetchone())[0]


async def count_sent_by(sender_tg_id: int) -> int:
    cur = await c().execute("SELECT COUNT(*) FROM messages WHERE from_id = ?", (sender_tg_id,))
    return (await cur.fetchone())[0]


async def count_sent_between(sender_tg_id: int, owner_tg_id: int, since_iso: str | None = None) -> int:
    sql = (
        "SELECT COUNT(*) FROM messages m JOIN threads t ON t.id = m.thread_id "
        "WHERE m.from_id = ? AND t.owner_id = ?"
    )
    params: list = [sender_tg_id, owner_tg_id]
    if since_iso:
        sql += " AND datetime(m.created_at) >= datetime(?)"
        params.append(since_iso)
    cur = await c().execute(sql, params)
    return (await cur.fetchone())[0]


async def count_messages_from_sender_since(sender_tg_id: int, since_iso: str) -> int:
    cur = await c().execute(
        "SELECT COUNT(*) FROM messages WHERE from_id = ? AND datetime(created_at) >= datetime(?)",
        (sender_tg_id, since_iso),
    )
    return (await cur.fetchone())[0]


async def clear_owner_threads(owner_tg_id: int) -> None:
    await c().execute(
        "DELETE FROM messages WHERE thread_id IN (SELECT id FROM threads WHERE owner_id = ?)",
        (owner_tg_id,),
    )
    await c().execute("DELETE FROM threads WHERE owner_id = ?", (owner_tg_id,))
    await c().commit()


# ---------------------------------------------------------------- blocks

async def is_blocked(owner_tg_id: int, sender_tg_id: int) -> bool:
    cur = await c().execute(
        "SELECT 1 FROM blocks WHERE owner_id = ? AND sender_id = ?", (owner_tg_id, sender_tg_id)
    )
    return await cur.fetchone() is not None


async def add_block(owner_tg_id: int, sender_tg_id: int) -> None:
    await c().execute(
        "INSERT OR IGNORE INTO blocks (owner_id, sender_id) VALUES (?, ?)",
        (owner_tg_id, sender_tg_id),
    )
    await c().commit()


async def remove_block(owner_tg_id: int, sender_tg_id: int) -> None:
    await c().execute(
        "DELETE FROM blocks WHERE owner_id = ? AND sender_id = ?", (owner_tg_id, sender_tg_id)
    )
    await c().commit()


# ---------------------------------------------------------------- reports

async def add_report(message_id: int, reporter_tg_id: int, reason: str) -> int:
    cur = await c().execute(
        "INSERT INTO reports (message_id, reporter_id, reason) VALUES (?, ?, ?)",
        (message_id, reporter_tg_id, reason),
    )
    await c().commit()
    return cur.lastrowid


async def open_reports() -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT * FROM reports WHERE status = 'open' ORDER BY created_at DESC"
    )
    return list(await cur.fetchall())


async def get_report(report_id: int) -> aiosqlite.Row | None:
    cur = await c().execute("SELECT * FROM reports WHERE id = ?", (report_id,))
    return await cur.fetchone()


async def set_report_status(report_id: int, status: str) -> None:
    await c().execute("UPDATE reports SET status = ? WHERE id = ?", (status, report_id))
    await c().commit()


async def reports_against(tg_id: int) -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT r.* FROM reports r JOIN messages m ON m.id = r.message_id "
        "WHERE m.from_id = ? ORDER BY r.created_at DESC",
        (tg_id,),
    )
    return list(await cur.fetchall())


# ---------------------------------------------------------------- ads

async def active_ads() -> list[aiosqlite.Row]:
    cur = await c().execute("SELECT * FROM ads WHERE is_active = 1")
    return list(await cur.fetchall())


async def all_ads() -> list[aiosqlite.Row]:
    cur = await c().execute("SELECT * FROM ads ORDER BY id DESC")
    return list(await cur.fetchall())


async def add_ad(text: str, url: str) -> None:
    await c().execute("INSERT INTO ads (text, url) VALUES (?, ?)", (text, url))
    await c().commit()


async def delete_ad(ad_id: int) -> None:
    await c().execute("DELETE FROM ads WHERE id = ?", (ad_id,))
    await c().commit()


# ---------------------------------------------------------------- settings

async def set_setting(key: str, value: str) -> None:
    await c().execute(
        "INSERT INTO settings_kv (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    await c().commit()


def get_setting_sync(key: str, default: str = "") -> str:
    con = sqlite3.connect(DB_PATH)
    try:
        cur = con.execute("SELECT value FROM settings_kv WHERE key = ?", (key,))
        row = cur.fetchone()
        return row[0] if row else default
    finally:
        con.close()


async def get_setting(key: str, default: str = "") -> str:
    cur = await c().execute("SELECT value FROM settings_kv WHERE key = ?", (key,))
    row = await cur.fetchone()
    return row["value"] if row else default


# ---------------------------------------------------------------- admin log

async def log_admin(admin_id: int, action: str, payload: dict | None = None) -> None:
    await c().execute(
        "INSERT INTO admin_log (admin_id, action, payload) VALUES (?, ?, ?)",
        (admin_id, action, json.dumps(payload, ensure_ascii=False) if payload else None),
    )
    await c().commit()


async def admin_log(limit: int = 100) -> list[aiosqlite.Row]:
    cur = await c().execute("SELECT * FROM admin_log ORDER BY id DESC LIMIT ?", (limit,))
    return list(await cur.fetchall())


# ---------------------------------------------------------------- stats

async def count_users() -> int:
    cur = await c().execute("SELECT COUNT(*) FROM users")
    return (await cur.fetchone())[0]


async def count_new_users(since_iso: str) -> int:
    cur = await c().execute("SELECT COUNT(*) FROM users WHERE datetime(created_at) >= datetime(?)", (since_iso,))
    return (await cur.fetchone())[0]


async def count_active(since_iso: str) -> int:
    cur = await c().execute("SELECT COUNT(*) FROM users WHERE datetime(last_seen) >= datetime(?)", (since_iso,))
    return (await cur.fetchone())[0]


async def count_messages(since_iso: str | None = None) -> int:
    if since_iso:
        cur = await c().execute(
            "SELECT COUNT(*) FROM messages WHERE datetime(created_at) >= datetime(?)", (since_iso,)
        )
    else:
        cur = await c().execute("SELECT COUNT(*) FROM messages")
    return (await cur.fetchone())[0]


async def count_premium() -> int:
    cur = await c().execute(
        "SELECT COUNT(*) FROM users WHERE premium_until IS NOT NULL AND datetime(premium_until) > datetime(?)",
        (utcnow().isoformat(),),
    )
    return (await cur.fetchone())[0]


async def count_payments(type_: str, since_iso: str | None = None) -> int:
    sql = "SELECT COUNT(*) FROM payments WHERE type = ?"
    params: list = [type_]
    if since_iso:
        sql += " AND datetime(created_at) >= datetime(?)"
        params.append(since_iso)
    cur = await c().execute(sql, params)
    return (await cur.fetchone())[0]


async def last_payments(limit: int = 50) -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT p.*, u.username, u.first_name FROM payments p "
        "LEFT JOIN users u ON u.tg_id = p.user_id ORDER BY p.id DESC LIMIT ?",
        (limit,),
    )
    return list(await cur.fetchall())


async def add_payment(user_id: int, amount: int, type_: str, ref_id: int | None = None) -> None:
    await c().execute(
        "INSERT INTO payments (user_id, amount, type, ref_id) VALUES (?, ?, ?, ?)",
        (user_id, amount, type_, ref_id),
    )
    await c().commit()


async def has_ref_bonus(ref_tg_id: int, ref_user_tg_id: int) -> bool:
    """Бонус рефереру за покупку конкретного реферала уже начислялся?"""
    cur = await c().execute(
        "SELECT 1 FROM payments WHERE user_id = ? AND type = 'ref_bonus' AND ref_id = ?",
        (ref_tg_id, ref_user_tg_id),
    )
    return await cur.fetchone() is not None


async def top_receivers(limit: int = 5) -> list[aiosqlite.Row]:
    cur = await c().execute(
        "SELECT t.owner_id, COUNT(m.id) AS cnt, u.username, u.first_name "
        "FROM messages m JOIN threads t ON t.id = m.thread_id "
        "LEFT JOIN users u ON u.tg_id = t.owner_id "
        "GROUP BY t.owner_id ORDER BY cnt DESC LIMIT ?",
        (limit,),
    )
    return list(await cur.fetchall())


async def messages_sent_by_user(tg_id: int) -> int:
    cur = await c().execute("SELECT COUNT(*) FROM messages WHERE from_id = ?", (tg_id,))
    return (await cur.fetchone())[0]


async def messages_received_by_user(tg_id: int) -> int:
    cur = await c().execute(
        "SELECT COUNT(*) FROM messages m JOIN threads t ON t.id = m.thread_id "
        "WHERE t.owner_id = ? AND m.from_id != ?",
        (tg_id, tg_id),
    )
    return (await cur.fetchone())[0]


async def count_threads_owner(tg_id: int) -> int:
    cur = await c().execute("SELECT COUNT(*) FROM threads WHERE owner_id = ?", (tg_id,))
    return (await cur.fetchone())[0]


async def unread_count_all(tg_id: int) -> int:
    cur = await c().execute(
        "SELECT COUNT(*) FROM messages m JOIN threads t ON t.id = m.thread_id "
        "WHERE t.owner_id = ? AND m.is_read = 0 AND m.from_id != ?",
        (tg_id, tg_id),
    )
    return (await cur.fetchone())[0]
