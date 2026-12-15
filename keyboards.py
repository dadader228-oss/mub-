"""
Все клавиатуры бота.
"""

from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from config import ADMIN_CONTACT_LINK


def remove_kb() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


# ---------- Клиентское меню ----------

def client_main_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="Пожертвовать")
    builder.button(text="Оплатить по счёту")
    builder.button(text="Связаться с админом")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def contact_admin_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Написать админу", url=ADMIN_CONTACT_LINK)
    return builder.as_markup()


# ---------- Админское меню ----------

def admin_main_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="Выставить счёт")
    builder.button(text="Админ-панель")
    builder.button(text="Клиентское меню")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def admin_panel_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="Все счета", callback_data="admin:all_invoices:0")
    builder.button(text="По клиенту", callback_data="admin:by_client")
    builder.button(text="Просроченные", callback_data="admin:expired")
    builder.button(text="« Назад", callback_data="admin:back")
    builder.adjust(1)
    return builder.as_markup()


def cancel_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="Отмена")
    return builder.as_markup(resize_keyboard=True)


def yes_no_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="Да")
    builder.button(text="Нет")
    builder.button(text="Отмена")
    builder.adjust(2, 1)
    return builder.as_markup(resize_keyboard=True)


def self_or_cancel_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.button(text="Себе")
    builder.button(text="Отмена")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


# ---------- Счета (inline) ----------

def invoice_list_kb(
    invoices: list, page: int = 0, prefix: str = "pay_inv"
) -> InlineKeyboardMarkup:
    """Список счетов с кнопками выбора."""
    builder = InlineKeyboardBuilder()
    for inv in invoices:
        status_emoji = {
            "created": "⏳",
            "paid": "✅",
            "done": "🏁",
            "expired": "⏰",
        }.get(inv["status"], "❓")
        text = f"{status_emoji} №{inv['id']} — {inv['total']} ⭐"
        builder.button(
            text=text,
            callback_data=f"{prefix}:{inv['id']}",
        )
    builder.adjust(1)
    return builder.as_markup()


def admin_invoice_actions_kb(invoice_id: int, page: int = 0) -> InlineKeyboardMarkup:
    """Кнопки ручной смены статуса + навигация."""
    builder = InlineKeyboardBuilder()
    builder.button(text="Оплачен", callback_data=f"admin:set_paid:{invoice_id}:{page}")
    builder.button(text="Выполнен", callback_data=f"admin:set_done:{invoice_id}:{page}")
    builder.button(text="« Назад к списку", callback_data=f"admin:all_invoices:{page}")
    builder.adjust(2, 1)
    return builder.as_markup()


def pagination_kb(
    page: int, total_pages: int, prefix: str = "admin:all_invoices"
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if page > 0:
        builder.button(text="« Назад", callback_data=f"{prefix}:{page - 1}")
    if page < total_pages - 1:
        builder.button(text="Вперёд »", callback_data=f"{prefix}:{page + 1}")
    builder.button(text="« В меню", callback_data="admin:back")
    builder.adjust(2, 1)
    return builder.as_markup()
