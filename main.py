"""
Telegram-бот для приёма платежей в Telegram Stars (XTR).
Простая архитектура: aiogram 3 + sqlite3 + FSM.
Запуск: python main.py
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message,
    CallbackQuery,
    LabeledPrice,
    PreCheckoutQuery,
    FSInputFile,
)

import db
from config import (
    BOT_TOKEN,
    ADMIN_IDS,
    OWNER_ID,
    ADMIN_CONTACT,
    ADMIN_CONTACT_LINK,
    INVOICE_TIMEOUT_HOURS,
)
from keyboards import (
    client_main_kb,
    admin_main_kb,
    admin_panel_kb,
    cancel_kb,
    yes_no_kb,
    self_or_cancel_kb,
    contact_admin_kb,
    invoice_list_kb,
    admin_invoice_actions_kb,
    pagination_kb,
    remove_kb,
)
from utils import (
    generate_receipt_pdf,
    format_invoice_short,
    format_invoice_full,
    notify_admins,
)

# ---------- Логирование ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("bot.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ---------- Бот и диспетчер ----------
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
router = Router()
dp.include_router(router)


# ---------- FSM-состояния ----------
class PayStates(StatesGroup):
    waiting_service_name = State()
    waiting_service_price = State()
    waiting_more = State()
    waiting_client = State()


class DonateStates(StatesGroup):
    waiting_amount = State()


class AdminStates(StatesGroup):
    waiting_client_query = State()


# ---------- Хелперы ----------
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def parse_positive_int(text: str) -> Optional[int]:
    """Пытаемся распарсить целое > 0."""
    try:
        value = int(text.strip())
        if value > 0:
            return value
    except (ValueError, TypeError):
        pass
    return None


# ============================================================
# /start
# ============================================================
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = message.from_user
    role = "admin" if is_admin(user.id) else "user"
    db.upsert_user(user.id, user.username, role)

    if is_admin(user.id):
        await message.answer(
            f"Привет, админ!\n"
            f"Используй кнопки ниже или команды:\n"
            f"/pay — выставить счёт\n"
            f"/admin — админ-панель",
            reply_markup=admin_main_kb(),
        )
    else:
        await message.answer(
            "Добро пожаловать!\n"
            "Здесь можно оплатить услуги звёздами Telegram или сделать пожертвование.",
            reply_markup=client_main_kb(),
        )


# ============================================================
# Клиентское меню
# ============================================================
@router.message(F.text == "Клиентское меню")
async def switch_to_client_menu(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer("Клиентское меню:", reply_markup=client_main_kb())


@router.message(F.text == "Связаться с админом")
async def contact_admin(message: Message):
    await message.answer(
        f"По вопросам пишите админу: {ADMIN_CONTACT}",
        reply_markup=contact_admin_kb(),
    )


# ---------- Пожертвование ----------
@router.message(F.text == "Пожертвовать")
async def donate_start(message: Message, state: FSMContext):
    await state.set_state(DonateStates.waiting_amount)
    await message.answer(
        "Введите сумму пожертвования в звёздах (целое число > 0):",
        reply_markup=cancel_kb(),
    )


@router.message(DonateStates.waiting_amount, F.text == "Отмена")
@router.message(PayStates.waiting_service_name, F.text == "Отмена")
@router.message(PayStates.waiting_service_price, F.text == "Отмена")
@router.message(PayStates.waiting_more, F.text == "Отмена")
@router.message(PayStates.waiting_client, F.text == "Отмена")
@router.message(AdminStates.waiting_client_query, F.text == "Отмена")
async def cancel_any(message: Message, state: FSMContext):
    await state.clear()
    kb = admin_main_kb() if is_admin(message.from_user.id) else client_main_kb()
    await message.answer("Отменено.", reply_markup=kb)


@router.message(DonateStates.waiting_amount)
async def donate_amount(message: Message, state: FSMContext):
    amount = parse_positive_int(message.text or "")
    if amount is None:
        await message.answer("Нужно целое число больше 0. Попробуйте ещё раз:")
        return

    user = message.from_user
    invoice_id = db.create_invoice(
        client_tg_id=user.id,
        client_username=user.username,
        total=amount,
        admin_tg_id=OWNER_ID,
        kind="donation",
    )
    db.add_invoice_item(invoice_id, "Пожертвование", amount, 1)

    await state.clear()

    prices = [LabeledPrice(label="Пожертвование", amount=amount)]
    try:
        await bot.send_invoice(
            chat_id=user.id,
            title="Пожертвование",
            description=f"Пожертвование на сумму {amount} ⭐",
            payload=f"donation:{invoice_id}",
            provider_token="",  # для Stars пустой
            currency="XTR",
            prices=prices,
        )
        await message.answer(
            "Счёт на пожертвование отправлен. Оплатите его, пожалуйста.",
            reply_markup=client_main_kb() if not is_admin(user.id) else admin_main_kb(),
        )
    except Exception as e:
        logger.exception("Ошибка отправки invoice пожертвования: %s", e)
        await message.answer("Не удалось создать счёт. Попробуйте позже.")


# ---------- Оплатить по счёту ----------
@router.message(F.text == "Оплатить по счёту")
async def pay_existing(message: Message):
    user = message.from_user
    invoices = db.get_user_invoices(user.id, status="created")
    if not invoices:
        await message.answer(
            "Нет активных счетов.",
            reply_markup=client_main_kb() if not is_admin(user.id) else admin_main_kb(),
        )
        return

    await message.answer(
        "Ваши неоплаченные счета. Выберите нужный:",
        reply_markup=invoice_list_kb(invoices, prefix="pay_inv"),
    )


@router.callback_query(F.data.startswith("pay_inv:"))
async def pay_invoice_callback(callback: CallbackQuery):
    invoice_id = int(callback.data.split(":")[1])
    inv = db.get_invoice(invoice_id)
    if not inv:
        await callback.answer("Счёт не найден", show_alert=True)
        return

    if inv["client_tg_id"] != callback.from_user.id:
        await callback.answer("Это не ваш счёт", show_alert=True)
        return

    if inv["status"] == "expired":
        await callback.message.answer(
            "Счёт просрочен, свяжитесь с админом.",
            reply_markup=contact_admin_kb(),
        )
        await callback.answer()
        return

    if inv["status"] != "created":
        await callback.answer(f"Счёт уже в статусе: {inv['status']}", show_alert=True)
        return

    # Формируем описание
    items = inv.get("items") or []
    desc_lines = [f"• {it['name']} — {it['price']} ⭐" for it in items]
    description = "\n".join(desc_lines) if desc_lines else f"Счёт №{invoice_id}"
    if len(description) > 250:
        description = description[:247] + "..."

    prices = [LabeledPrice(label=it["name"][:32], amount=it["price"]) for it in items]
    if not prices:
        prices = [LabeledPrice(label="Услуги", amount=inv["total"])]

    try:
        await bot.send_invoice(
            chat_id=callback.from_user.id,
            title="Счёт за услуги",
            description=description,
            payload=f"service:{invoice_id}",
            provider_token="",
            currency="XTR",
            prices=prices,
        )
        await callback.answer()
    except Exception as e:
        logger.exception("Ошибка отправки invoice: %s", e)
        await callback.answer("Не удалось отправить счёт", show_alert=True)


# ============================================================
# Админ: выставление счёта (/pay)
# ============================================================
@router.message(Command("pay"))
@router.message(F.text == "Выставить счёт")
async def pay_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("Команда только для админов.")
        return

    await state.clear()
    await state.set_state(PayStates.waiting_service_name)
    await state.update_data(items=[])
    await message.answer(
        "Что за услуга? (название)",
        reply_markup=cancel_kb(),
    )


@router.message(PayStates.waiting_service_name)
async def pay_service_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()
    if not name or name == "Отмена":
        return
    await state.update_data(current_name=name)
    await state.set_state(PayStates.waiting_service_price)
    await message.answer(
        f"Услуга: «{name}»\nЦена в звёздах? (целое число > 0)",
        reply_markup=cancel_kb(),
    )


@router.message(PayStates.waiting_service_price)
async def pay_service_price(message: Message, state: FSMContext):
    price = parse_positive_int(message.text or "")
    if price is None:
        await message.answer("Нужно целое число больше 0. Попробуйте ещё раз:")
        return

    data = await state.get_data()
    items = data.get("items", [])
    items.append({"name": data["current_name"], "price": price})
    await state.update_data(items=items, current_name=None)

    total = sum(i["price"] for i in items)
    await state.set_state(PayStates.waiting_more)
    await message.answer(
        f"Добавлено. Текущая сумма: {total} ⭐\nДобавить ещё услугу?",
        reply_markup=yes_no_kb(),
    )


@router.message(PayStates.waiting_more, F.text == "Да")
async def pay_more_yes(message: Message, state: FSMContext):
    await state.set_state(PayStates.waiting_service_name)
    await message.answer("Что за услуга?", reply_markup=cancel_kb())


@router.message(PayStates.waiting_more, F.text == "Нет")
async def pay_more_no(message: Message, state: FSMContext):
    data = await state.get_data()
    items = data.get("items", [])
    if not items:
        await message.answer("Нет ни одной услуги. Начните заново /pay")
        await state.clear()
        return

    await state.set_state(PayStates.waiting_client)
    total = sum(i["price"] for i in items)
    await message.answer(
        f"Итого услуг: {len(items)}, сумма: {total} ⭐\n\n"
        f"Введите ID или @username клиента, либо нажмите «Себе»:",
        reply_markup=self_or_cancel_kb(),
    )


@router.message(PayStates.waiting_client)
async def pay_client(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if text == "Отмена":
        return

    data = await state.get_data()
    items = data.get("items", [])
    total = sum(i["price"] for i in items)
    admin = message.from_user

    # Определяем клиента
    if text == "Себе":
        client_tg_id = admin.id
        client_username = admin.username
    else:
        # Пробуем как ID
        try:
            client_tg_id = int(text)
            client_username = None
        except ValueError:
            # Как username
            username = text.lstrip("@")
            client_tg_id = None
            client_username = username
            # Попробуем найти в базе
            # Если не нашли — всё равно создадим счёт, но отправим invoice не сможем по username
            # Поэтому требуем числовой ID, если не «Себе»
            await message.answer(
                "Сейчас нужно указать числовой Telegram ID клиента "
                "(его можно узнать через @userinfobot или аналоги).\n"
                "Или нажмите «Себе».",
                reply_markup=self_or_cancel_kb(),
            )
            return

    # Создаём счёт в БД
    invoice_id = db.create_invoice(
        client_tg_id=client_tg_id,
        client_username=client_username,
        total=total,
        admin_tg_id=admin.id,
        kind="service",
    )
    for it in items:
        db.add_invoice_item(invoice_id, it["name"], it["price"], 1)

    inv = db.get_invoice(invoice_id)
    await state.clear()

    # Описание для invoice
    desc_lines = [f"• {it['name']} — {it['price']} ⭐" for it in items]
    description = "\n".join(desc_lines)
    if len(description) > 250:
        description = description[:247] + "..."

    prices = [LabeledPrice(label=it["name"][:32], amount=it["price"]) for it in items]

    # Отправляем invoice клиенту
    try:
        await bot.send_invoice(
            chat_id=client_tg_id,
            title="Счёт за услуги",
            description=description,
            payload=f"service:{invoice_id}",
            provider_token="",
            currency="XTR",
            prices=prices,
        )
        await message.answer(
            f"✅ Счёт №{invoice_id} на {total} ⭐ отправлен клиенту (ID {client_tg_id}).",
            reply_markup=admin_main_kb(),
        )
    except Exception as e:
        logger.exception("Не удалось отправить invoice клиенту %s: %s", client_tg_id, e)
        await message.answer(
            f"Счёт №{invoice_id} создан в базе, но отправить invoice не удалось:\n{e}\n"
            f"Клиент сможет найти его через «Оплатить по счёту».",
            reply_markup=admin_main_kb(),
        )

    # Уведомление всем админам
    items_text = "\n".join(f"• {it['name']} — {it['price']} ⭐" for it in items)
    notify_text = (
        f"📄 <b>Новый счёт №{invoice_id}</b>\n"
        f"Клиент: {client_username or client_tg_id}\n"
        f"Сумма: {total} ⭐\n"
        f"Статус: created\n\n"
        f"{items_text}"
    )
    await notify_admins(bot, notify_text)


# ============================================================
# Админ-панель
# ============================================================
@router.message(Command("admin"))
@router.message(F.text == "Админ-панель")
async def admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("Только для админов.")
        return
    await state.clear()
    await message.answer("Админ-панель:", reply_markup=admin_panel_kb())


@router.callback_query(F.data == "admin:back")
async def admin_back(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Админ-панель:", reply_markup=admin_panel_kb())
    await callback.answer()


@router.callback_query(F.data.startswith("admin:all_invoices:"))
async def admin_all_invoices(callback: CallbackQuery):
    page = int(callback.data.split(":")[2])
    per_page = 5
    total = db.count_invoices()
    total_pages = max(1, (total + per_page - 1) // per_page)
    if page >= total_pages:
        page = total_pages - 1
    if page < 0:
        page = 0

    invoices = db.get_last_invoices(limit=per_page, offset=page * per_page)
    if not invoices:
        await callback.message.edit_text(
            "Счетов пока нет.",
            reply_markup=admin_panel_kb(),
        )
        await callback.answer()
        return

    lines = [f"<b>Все счета</b> (стр. {page + 1}/{total_pages})\n"]
    for inv in invoices:
        lines.append(format_invoice_short(inv))

    text = "\n".join(lines)

    # Кнопки по каждому счёту + пагинация
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    builder = InlineKeyboardBuilder()
    for inv in invoices:
        builder.button(
            text=f"№{inv['id']}",
            callback_data=f"admin:view:{inv['id']}:{page}",
        )
    builder.adjust(5)

    nav = pagination_kb(page, total_pages, prefix="admin:all_invoices")
    # Объединяем
    for row in nav.inline_keyboard:
        builder.row(*row)

    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("admin:view:"))
async def admin_view_invoice(callback: CallbackQuery):
    parts = callback.data.split(":")
    invoice_id = int(parts[2])
    page = int(parts[3]) if len(parts) > 3 else 0

    inv = db.get_invoice(invoice_id)
    if not inv:
        await callback.answer("Счёт не найден", show_alert=True)
        return

    text = format_invoice_full(inv)
    await callback.message.edit_text(
        text,
        reply_markup=admin_invoice_actions_kb(invoice_id, page),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:set_paid:"))
async def admin_set_paid(callback: CallbackQuery):
    parts = callback.data.split(":")
    invoice_id = int(parts[2])
    page = int(parts[3]) if len(parts) > 3 else 0

    db.update_status(invoice_id, "paid", paid_at=datetime.utcnow().isoformat())
    await callback.answer("Статус → paid")
    # Обновляем карточку
    inv = db.get_invoice(invoice_id)
    await callback.message.edit_text(
        format_invoice_full(inv),
        reply_markup=admin_invoice_actions_kb(invoice_id, page),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("admin:set_done:"))
async def admin_set_done(callback: CallbackQuery):
    parts = callback.data.split(":")
    invoice_id = int(parts[2])
    page = int(parts[3]) if len(parts) > 3 else 0

    db.update_status(invoice_id, "done")
    await callback.answer("Статус → done")
    inv = db.get_invoice(invoice_id)
    await callback.message.edit_text(
        format_invoice_full(inv),
        reply_markup=admin_invoice_actions_kb(invoice_id, page),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "admin:by_client")
async def admin_by_client(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.waiting_client_query)
    await callback.message.answer(
        "Введите Telegram ID или @username клиента:",
        reply_markup=cancel_kb(),
    )
    await callback.answer()


@router.message(AdminStates.waiting_client_query)
async def admin_client_query(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if text == "Отмена":
        return

    invoices = []
    try:
        tg_id = int(text)
        invoices = db.get_invoices_by_client(client_tg_id=tg_id)
    except ValueError:
        username = text.lstrip("@")
        invoices = db.get_invoices_by_client(username=username)

    await state.clear()

    if not invoices:
        await message.answer(
            "Счетов по этому клиенту не найдено.",
            reply_markup=admin_main_kb(),
        )
        return

    lines = [f"<b>Счета клиента</b> ({len(invoices)} шт.)\n"]
    for inv in invoices[:20]:
        lines.append(format_invoice_short(inv))

    await message.answer(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=admin_main_kb(),
    )


@router.callback_query(F.data == "admin:expired")
async def admin_expired(callback: CallbackQuery):
    # Берём все expired (и потенциально просроченные)
    with db.get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM invoices
            WHERE status = 'expired'
            ORDER BY id DESC
            LIMIT 30
            """
        ).fetchall()
        invoices = [dict(r) for r in rows]

    if not invoices:
        await callback.message.edit_text(
            "Просроченных счетов нет.",
            reply_markup=admin_panel_kb(),
        )
        await callback.answer()
        return

    lines = ["<b>Просроченные счета</b>\n"]
    for inv in invoices:
        lines.append(format_invoice_short(inv))

    await callback.message.edit_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=admin_panel_kb(),
    )
    await callback.answer()


# ============================================================
# Платежи: pre_checkout и successful_payment
# ============================================================
@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery):
    # Всегда подтверждаем — реальная проверка уже была при создании
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def on_successful_payment(message: Message):
    payment = message.successful_payment
    payload = payment.invoice_payload or ""
    user = message.from_user

    logger.info(
        "Успешный платёж: user=%s payload=%s amount=%s %s",
        user.id,
        payload,
        payment.total_amount,
        payment.currency,
    )

    invoice_id = None
    kind = "service"
    if payload.startswith("service:"):
        invoice_id = int(payload.split(":")[1])
        kind = "service"
    elif payload.startswith("donation:"):
        invoice_id = int(payload.split(":")[1])
        kind = "donation"

    if invoice_id is None:
        await message.answer("Оплата получена, но счёт не удалось сопоставить.")
        return

    inv = db.get_invoice(invoice_id)
    if not inv:
        await message.answer("Оплата получена, но счёт не найден в базе.")
        return

    # Обновляем статус
    paid_at = datetime.utcnow().isoformat()
    db.update_status(invoice_id, "paid", paid_at=paid_at)
    inv = db.get_invoice(invoice_id)  # обновлённый

    # Генерируем PDF
    try:
        pdf_path = generate_receipt_pdf(inv)
    except Exception as e:
        logger.exception("Ошибка генерации PDF: %s", e)
        pdf_path = None

    # Ответ клиенту
    if kind == "donation":
        await message.answer(
            f"🎁 Спасибо за пожертвование {payment.total_amount} ⭐!",
            reply_markup=client_main_kb() if not is_admin(user.id) else admin_main_kb(),
        )
        notify_text = (
            f"🎁 <b>Пожертвование</b> от {user.username or user.id} "
            f"на сумму {payment.total_amount} ⭐"
        )
    else:
        await message.answer(
            f"✅ Оплата счёта №{invoice_id} на {payment.total_amount} ⭐ прошла успешно!\n"
            f"Чек отправлен ниже.",
            reply_markup=client_main_kb() if not is_admin(user.id) else admin_main_kb(),
        )
        notify_text = (
            f"💰 <b>Оплачен счёт №{invoice_id}</b> от "
            f"{user.username or user.id} на сумму {payment.total_amount} ⭐"
        )

    # Отправляем PDF клиенту
    if pdf_path:
        try:
            await message.answer_document(
                FSInputFile(pdf_path),
                caption=f"Чек по счёту №{invoice_id}",
            )
        except Exception as e:
            logger.warning("Не удалось отправить PDF клиенту: %s", e)

    # Уведомляем админов + PDF
    await notify_admins(bot, notify_text, document_path=pdf_path)


# ============================================================
# Фоновая задача: просрочка счетов
# ============================================================
async def expire_invoices_loop():
    """Раз в 10 минут помечаем просроченные счета."""
    while True:
        try:
            candidates = db.get_expired_candidates()
            for inv in candidates:
                db.update_status(inv["id"], "expired")
                logger.info("Счёт №%s переведён в expired", inv["id"])
                await notify_admins(
                    bot,
                    f"⏰ Счёт №{inv['id']} просрочен "
                    f"(клиент: {inv.get('client_username') or inv.get('client_tg_id')})",
                )
        except Exception as e:
            logger.exception("Ошибка в expire_invoices_loop: %s", e)

        await asyncio.sleep(600)  # 10 минут


# ============================================================
# Запуск
# ============================================================
async def main():
    db.init_db()
    logger.info("БД инициализирована")

    # Запускаем фоновую задачу
    asyncio.create_task(expire_invoices_loop())

    logger.info("Бот запускается (polling)...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
