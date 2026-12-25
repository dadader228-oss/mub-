"""Точка входа бота. Регистрация хендлеров, polling."""

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import ErrorEvent

from config import BOT_TOKEN, ADMIN_ID
from db import init_db, close_db
from handlers import router

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
logger = logging.getLogger(__name__)


async def on_error(event: ErrorEvent) -> bool:
    exc = event.exception
    logger.error("Ошибка при обработке апдейта", exc_info=(type(exc), exc, exc.__traceback__))
    try:
        update = event.update
        if update.message:
            await update.message.answer("Что-то пошло не так. Попробуй позже.")
        elif update.callback_query:
            await update.callback_query.answer("Что-то пошло не так.", show_alert=True)
    except Exception:
        logger.exception("Не удалось отправить сообщение об ошибке")
    return True


async def main() -> None:
    if not ADMIN_ID:
        logger.warning("ADMIN_ID не задан — админка недоступна")

    await init_db()
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.errors.register(on_error)
    dp.include_router(router)
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await close_db()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот выключен")
