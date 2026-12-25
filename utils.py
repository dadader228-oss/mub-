"""Вспомогательные функции: premium, коды, rate-limit."""

import time
from datetime import datetime, timedelta, timezone

import db
from config import (
    RATE_LIMIT_GLOBAL_DAY,
    RATE_LIMIT_PER_THREAD_DAY,
    RATE_LIMIT_PER_THREAD_SEC,
)

# (sender_tg_id, owner_tg_id) -> monotonic время последней отправки
_LAST_SEND: dict[tuple[int, int], float] = {}

_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def gen_code(length: int = 8) -> str:
    import secrets

    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def has_premium(user) -> bool:
    if user is None:
        return False
    until = db.parse_iso(user["premium_until"])
    return bool(until and until > utcnow())


def premium_until_text(user) -> str:
    until = db.parse_iso(user["premium_until"]) if user else None
    if not until:
        return "—"
    return until.strftime("%d.%m.%Y")


def today_start_iso() -> str:
    now = utcnow()
    return now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()


async def check_rate_limit(sender_tg_id: int, owner_tg_id: int) -> tuple[bool, str]:
    """Проверка антиспама. Возвращает (ok, причина отказа)."""
    key = (sender_tg_id, owner_tg_id)
    now = time.monotonic()
    last = _LAST_SEND.get(key)
    if last is not None and now - last < RATE_LIMIT_PER_THREAD_SEC:
        return False, "slow"

    in_thread = await db.count_sent_between(sender_tg_id, owner_tg_id, today_start_iso())
    if in_thread >= RATE_LIMIT_PER_THREAD_DAY:
        return False, "thread_day"

    global_today = await db.count_messages_from_sender_since(sender_tg_id, today_start_iso())
    if global_today >= RATE_LIMIT_GLOBAL_DAY:
        return False, "global_day"

    _LAST_SEND[key] = now
    return True, ""


def ban_until_from_days(days: int) -> datetime | None:
    if days <= 0:
        return None
    return utcnow() + timedelta(days=days)


def extract_media(message) -> tuple[str | None, str | None]:
    """Вернуть (media_type, file_id) для поддерживаемых вложений."""
    if message.photo:
        return "photo", message.photo[-1].file_id
    if message.video:
        return "video", message.video.file_id
    if message.voice:
        return "voice", message.voice.file_id
    if message.audio:
        return "audio", message.audio.file_id
    if message.document:
        return "document", message.document.file_id
    if message.sticker:
        return "sticker", message.sticker.file_id
    return None, None


def preview(text: str | None, limit: int = 100) -> str:
    if not text:
        return "медиа-сообщение"
    import html

    text = text.replace("\n", " ").strip()
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return html.escape(text, quote=False)


def username_or_unknown(user) -> str:
    if user is None or not user["username"]:
        return "скрыт"
    return "@" + user["username"]
