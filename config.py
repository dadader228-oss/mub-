"""Конфигурация бота 'Некто'. Вставьте реальный BOT_TOKEN и ADMIN_ID."""

BOT_TOKEN = "ВСТАВЬТЕ_СЮДА"
ADMIN_ID = 0  # заменить на реальный tg_id. Можно расширить до set[int] для нескольких админов

PREMIUM_PRICE_STARS = 300
PREMIUM_DAYS = 30
PREMIUM_REVEALS_PER_DAY = 15

RATE_LIMIT_PER_THREAD_SEC = 10
RATE_LIMIT_PER_THREAD_DAY = 10
RATE_LIMIT_GLOBAL_DAY = 30

MAX_TEXT_LEN = 2000

REF_BONUS_DAYS = 3
REF_BONUS_ON_PREMIUM_DAYS = 7

REVEAL_RESET_TZ = "UTC"

DB_PATH = "bot.db"
