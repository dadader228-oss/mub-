"""
Простой слой работы с SQLite.
Никаких ORM, только сырой sqlite3.
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from config import DB_PATH, INVOICE_TIMEOUT_HOURS


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Создаём таблицы, если их ещё нет."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                role TEXT DEFAULT 'user',
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_tg_id INTEGER NOT NULL,
                client_username TEXT,
                total INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'created',  -- created, paid, done, expired
                kind TEXT NOT NULL DEFAULT 'service',   -- service / donation
                created_at TEXT NOT NULL,
                paid_at TEXT,
                expires_at TEXT,
                admin_tg_id INTEGER
            );

            CREATE TABLE IF NOT EXISTS invoice_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                price INTEGER NOT NULL,
                quantity INTEGER DEFAULT 1,
                FOREIGN KEY (invoice_id) REFERENCES invoices(id)
            );
            """
        )
        conn.commit()


def upsert_user(tg_id: int, username: Optional[str] = None, role: str = "user") -> None:
    """Регистрируем или обновляем пользователя."""
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (tg_id, username, role)
            VALUES (?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                username = COALESCE(excluded.username, users.username)
            """,
            (tg_id, username, role),
        )
        conn.commit()


def create_invoice(
    client_tg_id: int,
    client_username: Optional[str],
    total: int,
    admin_tg_id: int,
    kind: str = "service",
) -> int:
    """Создаём новый счёт и возвращаем его id."""
    now = datetime.utcnow()
    expires = now + timedelta(hours=INVOICE_TIMEOUT_HOURS)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO invoices (
                client_tg_id, client_username, total, status, kind,
                created_at, expires_at, admin_tg_id
            ) VALUES (?, ?, ?, 'created', ?, ?, ?, ?)
            """,
            (
                client_tg_id,
                client_username,
                total,
                kind,
                now.isoformat(),
                expires.isoformat(),
                admin_tg_id,
            ),
        )
        conn.commit()
        return cur.lastrowid


def add_invoice_item(invoice_id: int, name: str, price: int, quantity: int = 1) -> None:
    """Добавляем позицию в счёт."""
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO invoice_items (invoice_id, name, price, quantity)
            VALUES (?, ?, ?, ?)
            """,
            (invoice_id, name, price, quantity),
        )
        conn.commit()


def get_invoice(invoice_id: int) -> Optional[Dict[str, Any]]:
    """Получаем счёт вместе с позициями."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM invoices WHERE id = ?", (invoice_id,)
        ).fetchone()
        if not row:
            return None
        inv = dict(row)
        items = conn.execute(
            "SELECT * FROM invoice_items WHERE invoice_id = ?", (invoice_id,)
        ).fetchall()
        inv["items"] = [dict(i) for i in items]
        return inv


def get_user_invoices(
    client_tg_id: int, status: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Счета конкретного пользователя (опционально по статусу)."""
    with get_conn() as conn:
        if status:
            rows = conn.execute(
                """
                SELECT * FROM invoices
                WHERE client_tg_id = ? AND status = ?
                ORDER BY id DESC
                """,
                (client_tg_id, status),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM invoices
                WHERE client_tg_id = ?
                ORDER BY id DESC
                """,
                (client_tg_id,),
            ).fetchall()

        result = []
        for r in rows:
            inv = dict(r)
            items = conn.execute(
                "SELECT * FROM invoice_items WHERE invoice_id = ?", (inv["id"],)
            ).fetchall()
            inv["items"] = [dict(i) for i in items]
            result.append(inv)
        return result


def get_last_invoices(limit: int = 20, offset: int = 0) -> List[Dict[str, Any]]:
    """Последние N счетов (для админ-панели)."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM invoices
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        ).fetchall()
        result = []
        for r in rows:
            inv = dict(r)
            items = conn.execute(
                "SELECT * FROM invoice_items WHERE invoice_id = ?", (inv["id"],)
            ).fetchall()
            inv["items"] = [dict(i) for i in items]
            result.append(inv)
        return result


def get_invoices_by_client(
    client_tg_id: Optional[int] = None, username: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Поиск счетов по tg_id или username."""
    with get_conn() as conn:
        if client_tg_id is not None:
            rows = conn.execute(
                """
                SELECT * FROM invoices
                WHERE client_tg_id = ?
                ORDER BY id DESC
                """,
                (client_tg_id,),
            ).fetchall()
        elif username:
            rows = conn.execute(
                """
                SELECT * FROM invoices
                WHERE client_username = ? OR client_username = ?
                ORDER BY id DESC
                """,
                (username, username.lstrip("@")),
            ).fetchall()
        else:
            return []

        result = []
        for r in rows:
            inv = dict(r)
            items = conn.execute(
                "SELECT * FROM invoice_items WHERE invoice_id = ?", (inv["id"],)
            ).fetchall()
            inv["items"] = [dict(i) for i in items]
            result.append(inv)
        return result


def get_expired_candidates() -> List[Dict[str, Any]]:
    """Счета со статусом created, у которых истёк expires_at."""
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM invoices
            WHERE status = 'created' AND expires_at < ?
            """,
            (now,),
        ).fetchall()
        return [dict(r) for r in rows]


def update_status(
    invoice_id: int, status: str, paid_at: Optional[str] = None
) -> None:
    """Меняем статус счёта."""
    with get_conn() as conn:
        if paid_at:
            conn.execute(
                """
                UPDATE invoices
                SET status = ?, paid_at = ?
                WHERE id = ?
                """,
                (status, paid_at, invoice_id),
            )
        else:
            conn.execute(
                """
                UPDATE invoices
                SET status = ?
                WHERE id = ?
                """,
                (status, invoice_id),
            )
        conn.commit()


def count_invoices() -> int:
    """Общее количество счетов (для пагинации)."""
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM invoices").fetchone()
        return row["cnt"] if row else 0
