"""Все хендлеры: пользовательские и админские."""

from datetime import timedelta
from html import escape

from aiogram import F, Router, types
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    LabeledPrice,
    Message,
    CallbackQuery,
    PreCheckoutQuery,
    ReplyKeyboardRemove,
)
import config
import aiosqlite
import db
import keyboards as kb
import states as st
import texts as S
import utils as U
from config import ADMIN_ID

router = Router()

_bot_username_cache: str | None = None


async def _get_bot_username(bot) -> str:
    global _bot_username_cache
    if _bot_username_cache is None:
        me = await bot.get_me()
        _bot_username_cache = me.username or "bot"
    return _bot_username_cache


def _is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


def _price_stars() -> int:
    saved = db.get_setting_sync("premium_price_stars")
    try:
        return int(saved) if saved else config.PREMIUM_PRICE_STARS
    except ValueError:
        return config.PREMIUM_PRICE_STARS


def _reveals_per_day() -> int:
    saved = db.get_setting_sync("premium_reveals_per_day")
    try:
        return int(saved) if saved else config.PREMIUM_REVEALS_PER_DAY
    except ValueError:
        return config.PREMIUM_REVEALS_PER_DAY


def _maintenance_on() -> bool:
    val = db.get_setting_sync("maintenance", "0")
    return val == "1"


async def _ensure_user(entity: types.User | Message | CallbackQuery) -> aiosqlite.Row | None:
    """Принимает User, Message или CallbackQuery — создаёт/обновляет запись юзера."""
    user = getattr(entity, "from_user", None) or entity
    u = await db.get_user(user.id)
    if u is None:
        return await db.create_user(user.id, user.username, user.first_name)
    await db.update_profile(user.id, user.username, user.first_name)
    return await db.get_user(user.id)


async def _check_ban(message: Message) -> bool:
    u = await db.get_user(message.from_user.id)
    if u and u["is_banned"]:
        await message.answer("🚫 Ты забанен.")
        return True
    ban = await db.get_ban(message.from_user.id)
    if ban:
        await message.answer(f"🚫 Ты забанен. Причина: {escape(str(ban['reason'] or '—'))}")
        return True
    return False


async def _check_ban_cb(call: CallbackQuery) -> bool:
    ban = await db.get_ban(call.from_user.id)  # type: ignore[arg-type]
    if ban:
        await call.answer("Ты забанен.")
        return True
    return False


async def _check_maintenance(message: Message) -> bool:
    if _maintenance_on():
        await message.answer("Техперерыв, попробуй позже.")
        return True
    return False


async def _check_maintenance_cb(call: CallbackQuery) -> bool:
    if _maintenance_on():
        await call.answer("Техперерыв, попробуй позже.", show_alert=True)
        return True
    return False


async def _maybe_show_ad(bot, sender_tg_id: int, owner_tg_id: int) -> None:
    """Реклама после каждого 5-го отправленного сообщения. Подписчикам не показываем."""
    sender = await db.get_user_by_tg_id(sender_tg_id)
    if sender and U.has_premium(sender):
        return
    cnt = await db.count_messages_from_sender_since(sender_tg_id, U.today_start_iso())
    if cnt % 5 != 0:
        return
    ads = await db.active_ads()
    if not ads:
        return
    import random
    ad = random.choice(ads)
    try:
        await bot.send_message(
            sender_tg_id,
            f"{S.S['ad_sponsored']}\n«{escape(ad['text'] or '')}»",
            reply_markup=kb.ad_kb(ad["url"]),
        )
    except Exception:
        pass


# ================================================================ /start, menu

@router.message(CommandStart(deep_link=False))
async def start_root(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    await _ensure_user(message)
    await message.answer(S.S["menu_hi"], reply_markup=kb.first_start_kb())


@router.message(CommandStart(deep_link=True, magic=F.args.startswith("u_")))
async def start_link(message: Message, state: FSMContext, command: CommandStart) -> None:
    if await _check_ban(message):
        return
    if await _check_maintenance(message):
        return
    await state.clear()
    code = (command.args or "")[2:]
    owner = await db.get_user_by_link_code(code)
    if owner is None:
        await message.answer(S.S["link_not_found"])
        return
    u = await _ensure_user(message)
    if u["tg_id"] == owner["tg_id"]:
        await message.answer(S.S["link_own"])
        return
    if not owner["accept_msgs"]:
        await message.answer(S.S["link_accept_off"])
        return
    if await db.get_ban(owner["tg_id"]):
        await message.answer(S.S["link_banned"])
        return
    if await db.get_ban(u["tg_id"]):
        await message.answer(S.S["link_banned"])
        return
    if await db.is_blocked(owner["tg_id"], u["tg_id"]):
        await message.answer(S.S["thread_blocked_by_owner"])
        return
    await state.update_data(write_owner_tg_id=owner["tg_id"])
    await message.answer(
        S.S["link_write"],
        reply_markup=kb.write_start_kb(owner["tg_id"]),
    )


@router.callback_query(F.data.startswith("usr:write_start:"))
async def cb_write_start(call: CallbackQuery, state: FSMContext) -> None:
    if await _check_ban_cb(call):
        return
    if await _check_maintenance_cb(call):
        return
    owner_tg_id = int(call.data.split(":")[2])
    owner = await db.get_user_by_tg_id(owner_tg_id)
    if not owner or not owner["accept_msgs"]:
        await call.answer("Получатель не принимает сообщения.")
        return
    if await db.get_ban(owner_tg_id):
        await call.answer("Нельзя отправить.")
        return
    if await db.get_ban(call.from_user.id):  # type: ignore[arg-type]
        await call.answer("Нельзя отправить.")
        return
    if await db.is_blocked(owner_tg_id, call.from_user.id):  # type: ignore[arg-type]
        await call.answer(S.S["thread_blocked_by_owner"])
        return
    await state.update_data(write_owner_tg_id=owner_tg_id)
    await state.set_state(st.WaitingForAnonMessage.text)
    await call.message.answer("Введи текст анонимного сообщения:")  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("usr:copy:"))
async def cb_copy(call: CallbackQuery) -> None:
    code = call.data.split(":")[2]
    u = await db.get_user(call.from_user.id)  # type: ignore[arg-type]
    if not u or u["link_code"] != code:
        await call.answer("Это не твоя ссылка.")
        return
    username = await _get_bot_username(call.bot)  # type: ignore[arg-type]
    await call.answer(f"t.me/{username}?start=u_{code}", show_alert=True)


@router.message(CommandStart(deep_link=True, magic=F.args.startswith("ref_")))
async def start_ref(message: Message, state: FSMContext, command: CommandStart) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    code = (command.args or "")[4:]
    ref_owner = await db.get_user_by_ref_code(code)
    if ref_owner is None:
        await message.answer(S.S["link_not_found"])
        return
    u = await _ensure_user(message)
    if u["tg_id"] == ref_owner["tg_id"]:
        await message.answer(S.S["link_own"])
        return
    if u["ref_by"] is not None:
        await message.answer(S.S["menu_main"], reply_markup=kb.main_menu())
        return
    await db.set_ref_by(u["id"], ref_owner["tg_id"])
    await db.add_premium_days(ref_owner["id"], config.REF_BONUS_DAYS)
    await db.add_payment(ref_owner["tg_id"], config.REF_BONUS_DAYS * 10, "ref_bonus", u["tg_id"])
    try:
        await message.bot.send_message(  # type: ignore[attr-defined]
            ref_owner["tg_id"],
            f"🎉 По твоей ссылке пришёл новый пользователь — тебе начислено +{config.REF_BONUS_DAYS} дня Анонка+.",
        )
    except Exception:
        pass
    await message.answer(S.S["menu_main"], reply_markup=kb.main_menu())


@router.message(Command("menu"))
async def cmd_menu(message: Message) -> None:
    if await _check_ban(message):
        return
    await _ensure_user(message)
    await message.answer(S.S["menu_main"], reply_markup=kb.main_menu())


# ================================================================ общие кнопки

async def _link_view(user, bot) -> tuple[str, object]:
    u = await _ensure_user(user)
    u = await db.refresh_reveals(u["id"]) or u
    got = await db.messages_received_by_user(u["tg_id"])
    cur = await db.c().execute(
        "SELECT COUNT(*) FROM messages m JOIN threads t ON t.id=m.thread_id "
        "WHERE t.owner_id=? AND m.is_revealed=1", (u["tg_id"],)
    )
    revealed = (await cur.fetchone())[0]
    username = await _get_bot_username(bot)
    text = S.S["link_show"].format(bot=username, code=u["link_code"], got=got, revealed=revealed)
    return text, kb.my_link_kb(username, u["link_code"], bool(u["accept_msgs"]))


async def _premium_view(user) -> tuple[str, object]:
    u = await _ensure_user(user)
    u = await db.refresh_reveals(u["id"]) or u
    price = _price_stars()
    total = _reveals_per_day()
    if U.has_premium(u):
        text = (
            S.S["premium_active_title"] + "\n" +
            S.S["premium_active_text"].format(date=U.premium_until_text(u),
                                              left=u["reveal_left"], total=total)
        )
        return text, kb.premium_paid_kb(price)
    text = S.S["premium_free_title"] + "\n" + S.S["premium_free_text"].format(price=price)
    return text, kb.premium_free_kb(price)


async def _inbox_view(user) -> tuple[str, object]:
    u = await _ensure_user(user)
    u = await db.refresh_reveals(u["id"]) or u
    threads = await db.owner_threads(u["tg_id"], limit=20, offset=0)
    total = await db.count_threads_owner(u["tg_id"])
    unread = await db.unread_count_all(u["tg_id"])
    text = S.S["inbox_title"].format(unread=unread)
    if not threads:
        text += "\n" + S.S["inbox_empty"]
    return text, kb.inbox_kb(threads, 0, total)


async def _settings_view(user) -> tuple[str, object]:
    u = await _ensure_user(user)
    return S.S["settings_title"], kb.settings_kb(bool(u["notifications"]), bool(u["accept_msgs"]))


@router.callback_query(F.data == "usr:menu")
async def cb_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if await _check_ban_cb(call):
        return
    await _ensure_user(call.from_user)  # type: ignore[arg-type]
    await call.message.answer(S.S["menu_main"], reply_markup=kb.main_menu())  # type: ignore[union-attr]
    await call.answer()


# ---------- команды и кнопки нижнего меню

@router.message(Command("link"))
async def cmd_link(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    text, markup = await _link_view(message, message.bot)
    await message.answer(text, reply_markup=markup)


@router.message(Command("inbox"))
async def cmd_inbox(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    text, markup = await _inbox_view(message)
    await message.answer(text, reply_markup=markup)


@router.message(Command("settings"))
async def cmd_settings(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    text, markup = await _settings_view(message)
    await message.answer(text, reply_markup=markup)


@router.message(Command("premium"))
async def cmd_premium(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    text, markup = await _premium_view(message)
    await message.answer(text, reply_markup=markup)


@router.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    await message.answer(S.S["help_text"])


@router.message(Command("ref"))
async def cmd_ref(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    await state.clear()
    u = await _ensure_user(message)
    bot_name = await _get_bot_username(message.bot)
    refs = await db.count_refs(u["tg_id"])
    link = f"t.me/{bot_name}?start=ref_{u['ref_code']}"
    await message.answer(
        S.S["ref_help"] +
        f"\n\nТвоя ссылка: {link}\nПриглашено: {refs}\n"
        f"Бонус: +{config.REF_BONUS_DAYS} дней за друга, "
        f"+{config.REF_BONUS_ON_PREMIUM_DAYS} дней за его подписку."
    )


@router.message(Command("stop"))
async def cmd_stop(message: Message) -> None:
    if await _check_ban(message):
        return
    u = await _ensure_user(message)
    await db.set_flag(u["id"], "accept_msgs", 0)
    await message.answer(S.S["accept_off"])


@router.message(Command("resume"))
async def cmd_resume(message: Message) -> None:
    if await _check_ban(message):
        return
    u = await _ensure_user(message)
    await db.set_flag(u["id"], "accept_msgs", 1)
    await message.answer(S.S["accept_on"])


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.")


@router.message(F.text == S.S["btn_my_link"])
async def btn_my_link(message: Message, state: FSMContext) -> None:
    await cmd_link(message, state)


@router.message(F.text == S.S["btn_inbox"])
async def btn_inbox(message: Message, state: FSMContext) -> None:
    await cmd_inbox(message, state)


@router.message(F.text == S.S["btn_settings"])
async def btn_settings(message: Message, state: FSMContext) -> None:
    await cmd_settings(message, state)


@router.message(F.text == S.S["btn_premium"])
async def btn_premium(message: Message, state: FSMContext) -> None:
    await cmd_premium(message, state)


@router.message(F.text == S.S["btn_help"])
async def btn_help(message: Message, state: FSMContext) -> None:
    await cmd_help(message, state)


@router.message(F.text == S.S["btn_write"])
async def btn_write(message: Message, state: FSMContext) -> None:
    await cmd_write(message, state)


@router.callback_query(F.data == "usr:link")
async def cb_my_link(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    text, markup = await _link_view(call.from_user, call.bot)  # type: ignore[arg-type]
    await call.message.answer(text, reply_markup=markup)  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:toggle_accept")
async def cb_toggle_accept(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    new_val = 0 if u["accept_msgs"] else 1
    await db.set_flag(u["id"], "accept_msgs", new_val)
    text = S.S["accept_on"] if new_val else S.S["accept_off"]
    await call.message.answer(text)  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:premium")
async def cb_premium(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    text, markup = await _premium_view(call.from_user)  # type: ignore[arg-type]
    await call.message.answer(text, reply_markup=markup)  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:help")
async def cb_help(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    await call.message.answer(S.S["help_text"])  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:inbox")
async def cb_inbox(call: CallbackQuery, state: FSMContext) -> None:
    if await _check_ban_cb(call):
        return
    await state.clear()
    text, markup = await _inbox_view(call.from_user)  # type: ignore[arg-type]
    await call.message.answer(text, reply_markup=markup)  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:inbox_clear")
async def cb_inbox_clear(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    await call.message.answer("Удалить все входящие и треды?", reply_markup=kb.inbox_clear_confirm_kb())  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:inbox_clear_ok")
async def cb_inbox_clear_ok(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    await db.clear_owner_threads(u["tg_id"])
    await call.message.answer("Входящие очищены.")  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("usr:inbox:"))
async def cb_inbox_more(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    offset = int(call.data.split(":")[2])
    threads = await db.owner_threads(u["tg_id"], limit=20, offset=offset)
    total = await db.count_threads_owner(u["tg_id"])
    await call.message.answer("Ещё:", reply_markup=kb.inbox_kb(threads, offset, total))  # type: ignore[union-attr]
    await call.answer()


# ================================================================ написать анонимно

@router.message(Command("write"))
async def cmd_write(message: Message, state: FSMContext) -> None:
    if await _check_ban(message) or await _check_maintenance(message):
        return
    await state.clear()
    await message.answer("Пришли ссылку t.me/bot?start=u_XXXXXXXX или код получателя u_XXXXXXXX",
                         reply_markup=ReplyKeyboardRemove())
    await state.set_state(st.WaitingForAnonMessage.text)


@router.message(StateFilter(st.WaitingForAnonMessage.text))
async def anon_input_text(message: Message, state: FSMContext) -> None:
    if await _check_ban(message) or await _check_maintenance(message):
        return
    data = await state.get_data()
    owner_tg_id = data.get("write_owner_tg_id")
    if owner_tg_id is None:
        text_in = message.text or ""
        code = None
        for token in text_in.split():
            if "start=u_" in token:
                code = token.split("start=u_", 1)[1].split("&")[0][:8]
                break
            if token.startswith("u_") and len(token) >= 10:
                code = token[2:10]
                break
        if code:
            owner = await db.get_user_by_link_code(code)
            if owner:
                owner_tg_id = owner["tg_id"]
        if owner_tg_id is None:
            await message.answer("Не понял получателя. Пришли ссылку или код.")
            return
        await state.update_data(write_owner_tg_id=owner_tg_id)
    owner = await db.get_user_by_tg_id(owner_tg_id)
    if not owner or not owner["accept_msgs"]:
        await message.answer("Получатель не принимает сообщения.")
        await state.clear()
        return
    if owner["tg_id"] == message.from_user.id:
        await message.answer(S.S["link_own"])
        await state.clear()
        return
    if await db.get_ban(owner_tg_id):
        await message.answer("Нельзя отправить.")
        await state.clear()
        return
    if await db.get_ban(message.from_user.id):
        await message.answer("Нельзя отправить.")
        await state.clear()
        return
    if await db.is_blocked(owner_tg_id, message.from_user.id):
        await message.answer(S.S["thread_blocked_by_owner"])
        await state.clear()
        return
    text = message.text or ""
    if len(text) > config.MAX_TEXT_LEN:
        await message.answer(S.S["too_long"])
        return
    ok, reason = await U.check_rate_limit(message.from_user.id, owner_tg_id)
    if not ok:
        if reason == "slow":
            await message.answer("Погоди немного перед следующим сообщением.")
        elif reason == "thread_day":
            await message.answer("Лимит сообщений в этот тред на сегодня исчерпан.")
        else:
            await message.answer("Дневной лимит сообщений исчерпан.")
        await state.clear()
        return
    await state.update_data(write_text=text, write_owner_tg_id=owner_tg_id)
    await state.set_state(st.WaitingForAnonMessage.confirm)
    await message.answer(
        f"Отправить анонимно пользователю @{owner['username'] or 'без username'}?\n"
        f"Текст:\n«{U.preview(text)}»\n",
        reply_markup=kb.write_confirm_kb(),
    )


@router.callback_query(StateFilter(st.WaitingForAnonMessage.confirm), F.data == "usr:send_ok")
async def anon_send_ok(call: CallbackQuery, state: FSMContext) -> None:
    if await _check_ban_cb(call) or await _check_maintenance_cb(call):
        return
    data = await state.get_data()
    owner_tg_id = data.get("write_owner_tg_id")
    text = data.get("write_text")
    if owner_tg_id is None or text is None:
        await call.answer("Сессия устарела.", show_alert=True)
        await state.clear()
        return
    owner = await db.get_user_by_tg_id(owner_tg_id)
    if not owner or not owner["accept_msgs"]:
        await call.answer("Получатель не принимает сообщения.", show_alert=True)
        await state.clear()
        return
    if (
        await db.get_ban(owner_tg_id)
        or await db.get_ban(call.from_user.id)  # type: ignore[arg-type]
        or await db.is_blocked(owner_tg_id, call.from_user.id)  # type: ignore[arg-type]
    ):
        await call.answer("Нельзя отправить.", show_alert=True)
        await state.clear()
        return
    owner = await db.refresh_reveals(owner["id"]) or owner
    thread = await db.get_or_create_thread(owner["tg_id"], call.from_user.id)  # type: ignore[arg-type]
    await db.add_message(thread["id"], call.from_user.id, text)  # type: ignore[arg-type]
    auto = owner["auto_reply"]
    if auto:
        await db.add_message(thread["id"], owner["tg_id"], auto)
    await db.mark_thread_read(thread["id"], owner["tg_id"])
    bot = call.bot  # type: ignore[attr-defined]
    if owner["notifications"]:
        try:
            await bot.send_message(  # type: ignore[attr-defined]
                owner["tg_id"],
                S.S["thread_receive_owner"].format(n=thread["alias_number"], text=U.preview(text)),
                reply_markup=kb.thread_owner_kb(thread["id"], call.from_user.id,  # type: ignore[arg-type]
                                                U.has_premium(owner), owner["reveal_left"],
                                                _reveals_per_day(),
                                                bool(thread["is_blocked"])),
            )
        except Exception:
            pass
    await call.message.answer(S.S["thread_sent"])  # type: ignore[union-attr]
    if auto:
        await call.message.answer(f"💬 Автоответ получателя:\n«{U.preview(auto)}»")  # type: ignore[union-attr]
    await _maybe_show_ad(call.bot, call.from_user.id, owner_tg_id)  # type: ignore[arg-type]
    await call.answer("Отправлено")
    await state.clear()


@router.callback_query(StateFilter(st.WaitingForAnonMessage.confirm), F.data == "usr:send_edit")
async def anon_send_edit(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(st.WaitingForAnonMessage.text)
    await call.message.answer("Введи текст заново:")  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(StateFilter(st.WaitingForAnonMessage.confirm), F.data == "usr:send_cancel")
async def anon_send_cancel(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await call.message.answer("Отменено.")  # type: ignore[union-attr]
    await call.answer()


# ================================================================ входящие / тред

@router.callback_query(F.data.startswith("usr:thread:"))
async def cb_thread(call: CallbackQuery, state: FSMContext) -> None:
    if await _check_ban_cb(call):
        return
    thread_id = int(call.data.split(":")[2])
    thread = await db.get_thread(thread_id)
    if not thread:
        await call.answer("Тред не найден.")
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    if u["tg_id"] != thread["owner_id"]:
        await call.answer("Это не твой тред.")
        return
    u = await db.refresh_reveals(u["id"]) or u
    await db.mark_thread_read(thread_id, u["tg_id"])
    messages = await db.thread_messages(thread_id, limit=5)
    parts = []
    for m in reversed(messages):
        author = "Ты" if m["from_id"] == u["tg_id"] else f"Аноним №{thread['alias_number']}"
        parts.append(f"{author}: «{U.preview(m['text'])}»")
    text = "🎭 Переписка с владельцем ссылки\n" + ("\n".join(parts) if parts else "—")
    await call.message.answer(text, reply_markup=kb.thread_owner_kb(  # type: ignore[union-attr]
        thread_id, thread["sender_id"], U.has_premium(u), u["reveal_left"],
        _reveals_per_day(), bool(thread["is_blocked"])),
    )
    await call.answer()


@router.callback_query(F.data.startswith("usr:reply:"))
async def cb_reply(call: CallbackQuery, state: FSMContext) -> None:
    if await _check_ban_cb(call):
        return
    if await _check_maintenance_cb(call):
        return
    thread_id = int(call.data.split(":")[2])
    thread = await db.get_thread(thread_id)
    if not thread:
        await call.answer("Тред не найден.")
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    if u["tg_id"] != thread["owner_id"]:
        await call.answer("Это не твой тред.")
        return
    if thread["is_blocked"]:
        await call.answer(S.S["thread_blocked_by_me"], show_alert=True)
        return
    await state.update_data(reply_thread_id=thread_id)
    await state.set_state(st.WaitingForReply.text)
    await call.message.answer("Напиши ответ (он будет анонимным):")  # type: ignore[union-attr]
    await call.answer()


@router.message(StateFilter(st.WaitingForReply.text))
async def reply_send(message: Message, state: FSMContext) -> None:
    if await _check_ban(message) or await _check_maintenance(message):
        return
    data = await state.get_data()
    thread_id = data.get("reply_thread_id")
    if thread_id is None:
        await message.answer("Сессия устарела.")
        await state.clear()
        return
    thread = await db.get_thread(thread_id)
    if not thread:
        await message.answer("Тред не найден.")
        await state.clear()
        return
    u = await _ensure_user(message)
    if u["tg_id"] != thread["owner_id"]:
        await message.answer("Это не твой тред.")
        await state.clear()
        return
    if thread["is_blocked"]:
        await message.answer(S.S["thread_blocked_by_me"])
        await state.clear()
        return
    text = message.text or ""
    if len(text) > config.MAX_TEXT_LEN:
        await message.answer(S.S["too_long"])
        return
    ok, reason = await U.check_rate_limit(message.from_user.id, thread["sender_id"])
    if not ok:
        await message.answer("Лимит сообщений в тред исчерпан. Попробуй завтра.")
        await state.clear()
        return
    await db.add_message(thread["id"], message.from_user.id, text)
    await db.mark_thread_read(thread["id"], message.from_user.id)
    bot = message.bot  # type: ignore[attr-defined]
    try:
        await bot.send_message(thread["sender_id"],  # type: ignore[attr-defined]
                               f"🎭 Ответ от владельца ссылки:\n«{U.preview(text)}»")
    except Exception:
        pass
    await message.answer("✅ Ответ отправлен.")
    await state.clear()


# ==============================================================// блок / жалоба

@router.callback_query(F.data.startswith("usr:block_toggle:"))
async def cb_block_toggle(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    thread_id = int(call.data.split(":")[2])
    thread = await db.get_thread(thread_id)
    if not thread:
        await call.answer("Не найдено.")
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    if u["tg_id"] != thread["owner_id"]:
        await call.answer("Не твоя ссылка.")
        return
    new_blocked = not bool(thread["is_blocked"])
    await db.set_thread_blocked(thread_id, new_blocked)
    if new_blocked:
        await db.add_block(thread["owner_id"], thread["sender_id"])
    else:
        await db.remove_block(thread["owner_id"], thread["sender_id"])
    await call.answer("Заблокировано" if new_blocked else "Разблокировано")


@router.callback_query(F.data.startswith("usr:report:"))
async def cb_report(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    thread_id = int(call.data.split(":")[2])
    thread = await db.get_thread(thread_id)
    if not thread:
        await call.answer("Не найдено.")
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    if u["tg_id"] != thread["owner_id"]:
        await call.answer("Это не твой тред.")
        return
    await call.message.answer("Выбери причину жалобы:", reply_markup=kb.report_reasons_kb(thread_id))  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("usr:report_do:"))
async def cb_report_do(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    parts = call.data.split(":")
    thread_id = int(parts[2])
    reason = parts[3] if len(parts) > 3 and parts[3] in {"spam", "abuse", "scam", "other"} else "other"
    thread = await db.get_thread(thread_id)
    if not thread:
        await call.answer("Тред не найден.")
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    if u["tg_id"] != thread["owner_id"]:
        await call.answer("Это не твой тред.")
        return
    messages = await db.thread_messages(thread_id, limit=100)
    candidates = [m for m in messages if m["from_id"] != call.from_user.id]
    if not candidates:
        await call.answer("Нет сообщения для жалобы.")
        return
    last = candidates[-1]
    await db.add_report(last["id"], call.from_user.id, reason)  # type: ignore[arg-type]
    bot = call.bot  # type: ignore[attr-defined]
    try:
        await bot.send_message(  # type: ignore[attr-defined]
            config.ADMIN_ID,
            f"⚠️ Новая жалоба: {reason}\nТред #{thread_id}\nСообщение #{last['id']}",
        )
    except Exception:
        pass
    await call.message.answer("Жалоба отправлена администрации.")  # type: ignore[union-attr]
    await call.answer()


# ================================================================ настройки

@router.callback_query(F.data == "usr:settings")
async def cb_settings(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    text, markup = await _settings_view(call.from_user)  # type: ignore[arg-type]
    await call.message.answer(text, reply_markup=markup)  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:set_notif")
async def cb_set_notif(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    new_val = 0 if u["notifications"] else 1
    await db.set_flag(u["id"], "notifications", new_val)
    await call.answer(S.S["notifications_on" if new_val else "notifications_off"])


@router.callback_query(F.data == "usr:set_accept")
async def cb_set_accept(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    new_val = 0 if u["accept_msgs"] else 1
    await db.set_flag(u["id"], "accept_msgs", new_val)
    await call.answer(S.S["accept_on" if new_val else "accept_off"])


@router.callback_query(F.data == "usr:set_autoreply")
async def cb_set_autoreply(call: CallbackQuery, state: FSMContext) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    await state.update_data(ar_user_id=u["id"])
    await state.set_state(st.WaitingForAutoReply.text)
    if u["auto_reply"]:
        await call.message.answer(  # type: ignore[union-attr]
            f"Текущий автоответ: «{U.preview(u['auto_reply'])}»\nНовый текст (до 200 символов):",
            reply_markup=kb.autoreply_clear_kb(),
        )
    else:
        await call.message.answer(S.S["autoreply_enter"])  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:set_autoreply_clear")
async def cb_autoreply_clear(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    await db.set_auto_reply(u["id"], None)
    await call.answer(S.S["autoreply_clear"])


@router.message(StateFilter(st.WaitingForAutoReply.text))
async def autoreply_save(message: Message, state: FSMContext) -> None:
    if await _check_ban(message):
        return
    data = await state.get_data()
    text = (message.text or "").strip()
    if len(text) > 200:
        await message.answer("Слишком длинно (до 200 символов).")
        return
    ar_user_id = data.get("ar_user_id")
    if ar_user_id is None:
        await message.answer("Сессия устарела.")
        await state.clear()
        return
    await db.set_auto_reply(ar_user_id, text or None)
    await message.answer(S.S["autoreply_set"].format(text=U.preview(text) if text else "—"))
    await state.clear()


@router.callback_query(F.data == "usr:set_lang")
async def cb_set_lang(call: CallbackQuery) -> None:
    await call.answer("Язык пока только русский.")


@router.callback_query(F.data == "usr:me_stats")
async def cb_me_stats(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    sent = await db.messages_sent_by_user(u["tg_id"])
    received = await db.messages_received_by_user(u["tg_id"])
    await call.message.answer(  # type: ignore[union-attr]
        S.S["stats_me"].format(sent=sent, received=received),
    )
    await call.answer()


@router.callback_query(F.data == "usr:wipe")
async def cb_wipe(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    await call.message.answer(S.S["wipe_confirm"], reply_markup=kb.wipe_confirm_kb())  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "usr:wipe_ok")
async def cb_wipe_ok(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    await db.wipe_user(u["tg_id"])
    await call.message.answer(S.S["wiped"])  # type: ignore[union-attr]
    await call.answer()


# ================================================================ покупка премиума

@router.callback_query(F.data == "usr:buy_premium")
async def cb_buy_premium(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    await call.message.answer_invoice(  # type: ignore[union-attr]
        title=S.S["invoice_title"],
        description=S.S["invoice_desc"].format(price=_price_stars()),
        payload="premium_30",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label="Анонка+ 30 дней", amount=_price_stars())],
    )
    await call.answer()


@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery) -> None:
    await q.answer(ok=True)


@router.message(F.successful_payment)
async def successful_payment(message: Message) -> None:
    u = await _ensure_user(message)
    await db.add_premium_days(u["id"], config.PREMIUM_DAYS)
    amount = getattr(message.successful_payment, "total_amount", None) or _price_stars()
    await db.add_payment(u["tg_id"], amount, "premium")
    await db.log_admin(message.from_user.id, "buy_premium", {"days": config.PREMIUM_DAYS, "amount": amount})
    # Бонус рефереру за покупку реферала (один раз за каждого приглашённого)
    ref_tg = u["ref_by"]
    if ref_tg:
        already = await db.has_ref_bonus(ref_tg, u["tg_id"])
        if not already:
            ref_user = await db.get_user_by_tg_id(ref_tg)
            if ref_user:
                await db.add_premium_days(ref_user["id"], config.REF_BONUS_ON_PREMIUM_DAYS)
                await db.add_payment(ref_tg, config.REF_BONUS_ON_PREMIUM_DAYS * 10, "ref_bonus", u["tg_id"])
                try:
                    await message.bot.send_message(  # type: ignore[attr-defined]
                        ref_tg,
                        f"🎉 Твой реферал купил Анонка+ — тебе начислено +{config.REF_BONUS_ON_PREMIUM_DAYS} дней.",
                    )
                except Exception:
                    pass
    await message.answer(S.S["premium_paid"].format(total=_reveals_per_day()))
    await message.answer("Кнопка «👁 Кто это?» появилась под каждым входящим сообщением.")


# ================================================================ раскрытие

@router.callback_query(F.data.startswith("usr:reveal:"))
async def cb_reveal(call: CallbackQuery) -> None:
    if await _check_ban_cb(call):
        return
    thread_id = int(call.data.split(":")[2])
    thread = await db.get_thread(thread_id)
    if not thread:
        await call.answer("Не найдено.")
        return
    u = await _ensure_user(call.from_user)  # type: ignore[arg-type]
    if u["tg_id"] != thread["owner_id"]:
        await call.answer("Это не твой тред.")
        return
    u = await db.refresh_reveals(u["id"]) or u
    cur = await db.c().execute(
        "SELECT * FROM messages WHERE thread_id=? AND from_id=? AND is_revealed=0 ORDER BY id DESC LIMIT 1",
        (thread_id, thread["sender_id"]),
    )
    msg = await cur.fetchone()
    if msg is None:
        cur = await db.c().execute(
            "SELECT * FROM messages WHERE thread_id=? AND from_id=? AND is_revealed=1 ORDER BY id DESC LIMIT 1",
            (thread_id, thread["sender_id"]),
        )
        already = await cur.fetchone()
        if already:
            sender = await db.get_user_by_tg_id(thread["sender_id"])
            name = U.username_or_unknown(sender)
            await call.message.answer(S.S["reveal_already"].format(username=name))  # type: ignore[union-attr]
        else:
            await call.answer("Нет нераскрытых сообщений.")
        return
    if not U.has_premium(u) or u["reveal_left"] <= 0:
        await call.answer(S.S["reveal_limit_today"], show_alert=True)
        return
    sender = await db.get_user_by_tg_id(thread["sender_id"])
    name = U.username_or_unknown(sender)
    await db.spend_reveal(u["id"])
    u = await db.get_user(call.from_user.id)  # type: ignore[arg-type]
    await db.mark_revealed(msg["id"], u["tg_id"])
    if not sender or not sender["username"]:
        await call.message.answer(  # type: ignore[union-attr]
            S.S["reveal_no_username"].format(left=u["reveal_left"], total=_reveals_per_day())
        )
    else:
        await call.message.answer(  # type: ignore[union-attr]
            S.S["reveal_show"].format(username=sender["username"], left=u["reveal_left"],
                                      total=_reveals_per_day())
        )
    await db.log_admin(u["tg_id"], "reveal", {"thread": thread_id, "msg": msg["id"]})
    await call.answer()


# ================================================================ админка

@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    open_reports = len(await db.open_reports())
    d24 = (U.utcnow() - timedelta(hours=24)).isoformat()
    await message.answer(
        S.S["admin_panel"].format(
            users=await db.count_users(),
            active=await db.count_active(d24),
            msgs=await db.count_messages(U.today_start_iso()),
            premium=await db.count_premium(),
        ),
        reply_markup=kb.admin_panel_kb(open_reports),
    )


@router.callback_query(F.data == "adm:panel")
async def cb_admin_panel(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    open_reports = len(await db.open_reports())
    d24 = (U.utcnow() - timedelta(hours=24)).isoformat()
    await call.message.answer(  # type: ignore[union-attr]
        S.S["admin_panel"].format(
            users=await db.count_users(),
            active=await db.count_active(d24),
            msgs=await db.count_messages(U.today_start_iso()),
            premium=await db.count_premium(),
        ),
        reply_markup=kb.admin_panel_kb(open_reports),
    )
    await call.answer()


# ---------- статистика

@router.callback_query(F.data == "adm:stats")
async def cb_admin_stats(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    now = U.utcnow()
    d24 = (now - timedelta(hours=24)).isoformat()
    d7 = (now - timedelta(days=7)).isoformat()
    users = await db.count_users()
    new24 = await db.count_new_users(d24)
    new7 = await db.count_new_users(d7)
    total_msgs = await db.count_messages()
    today_msgs = await db.count_messages(U.today_start_iso())
    avg = round(total_msgs / users, 1) if users else 0.0
    premium_active = await db.count_premium()
    premium_today = await db.count_payments("premium", U.today_start_iso())
    conv = round(premium_active / users * 100, 1) if users else 0.0
    top = await db.top_receivers(5)
    top_lines = "\n".join(
        f"{i+1}. @{r['username'] or 'без username'} — {r['cnt']} анонимок" for i, r in enumerate(top)
    ) or "—"
    text = (
        S.S["admin_stats_title"] + "\n\n" +
        S.S["admin_stats_users"].format(users=users, new_24=new24, new_7d=new7) + "\n\n" +
        S.S["admin_stats_msgs"].format(total=total_msgs, today=today_msgs, avg=avg) + "\n\n" +
        S.S["admin_stats_premium"].format(active=premium_active, today=premium_today, conv=conv) + "\n\n" +
        S.S["admin_stats_ads"].format(shown=0, clicks=0, ctr=0.0) + "\n\n" +
        S.S["admin_stats_top"].format(top=top_lines)
    )
    await call.message.answer(text, reply_markup=kb.admin_stats_kb())  # type: ignore[union-attr]
    await call.answer()


# ---------- жалобы

@router.callback_query(F.data == "adm:reports")
async def cb_admin_reports(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    reports = await db.open_reports()
    await call.message.answer(  # type: ignore[union-attr]
        S.S["admin_reports_title"].format(n=len(reports)),
        reply_markup=kb.admin_reports_list_kb(reports),
    )
    await call.answer()


@router.callback_query(F.data.startswith("adm:report:"))
async def cb_admin_report_detail(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    report_id = int(call.data.split(":")[2])
    rep = await db.get_report(report_id)
    if not rep:
        await call.answer("Не найдено.")
        return
    msg = await db.get_message(rep["message_id"])
    reporter = await db.get_user_by_tg_id(rep["reporter_id"])
    thread = await db.get_thread(msg["thread_id"]) if msg else None
    owner_row = await db.get_user_by_tg_id(thread["owner_id"]) if thread else None
    sender_row = await db.get_user_by_tg_id(thread["sender_id"]) if thread else None
    ctx = len(await db.thread_messages(msg["thread_id"], limit=100)) if msg else 0
    text = S.S["admin_report_detail"].format(
        id=rep["id"],
        reason=escape(str(rep["reason"] or "")),
        reporter_user=escape(reporter["username"]) if reporter and reporter["username"] else "?",
        reporter_tg=rep["reporter_id"],
        owner_user=escape(owner_row["username"]) if owner_row and owner_row["username"] else "?",
        sender_user=escape(sender_row["username"]) if sender_row and sender_row["username"] else "?",
        sender_tg=thread["sender_id"] if thread else "?",
        text=U.preview(msg["text"]) if msg else "—",
        ctx=ctx,
    )
    await call.message.answer(  # type: ignore[union-attr]
        text,
        reply_markup=kb.admin_report_detail_kb(report_id,
                                               thread["sender_id"] if thread else 0,
                                               thread["owner_id"] if thread else 0),
    )
    await call.answer()


@router.callback_query(F.data.startswith("adm:rep_ignore:"))
async def cb_rep_ignore(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    rid = int(call.data.split(":")[2])
    await db.set_report_status(rid, "ignored")
    await db.log_admin(call.from_user.id, "report_ignore", {"report": rid})
    await call.answer(S.S["admin_report_ignored"])


@router.callback_query(F.data.startswith("adm:rep_warn:"))
async def cb_rep_warn(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    rid = int(call.data.split(":")[2])
    rep = await db.get_report(rid)
    await db.set_report_status(rid, "warned")
    await db.log_admin(call.from_user.id, "report_warn", {"report": rid})
    msg = await db.get_message(rep["message_id"]) if rep else None
    if msg:
        thread = await db.get_thread(msg["thread_id"])
        try:
            await call.bot.send_message(thread["sender_id"], S.S["warn_dm"].format(reason=escape(str(rep["reason"] or ""))))  # type: ignore[attr-defined]
        except Exception:
            pass
    await call.answer(S.S["admin_report_warned"])


@router.callback_query(F.data.startswith("adm:rep_ban:"))
async def cb_rep_ban(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    parts = call.data.split(":")
    rid = int(parts[2])
    target_tg = int(parts[4])
    rep = await db.get_report(rid)
    raw_reason = str(rep["reason"]) if rep and rep["reason"] else "жалоба"
    await db.set_ban(target_tg, raw_reason, None)
    await db.set_report_status(rid, "banned")
    await db.log_admin(call.from_user.id, "report_ban", {"report": rid, "target": target_tg})
    try:
        await call.bot.send_message(target_tg, f"🚫 Ты забанен. Причина: {escape(raw_reason)}")  # type: ignore[attr-defined]
    except Exception:
        pass
    await call.answer(S.S["admin_report_banned"])


# ---------- рассылка

@router.callback_query(F.data == "adm:broadcast")
async def cb_admin_broadcast(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    last = await db.get_setting("last_broadcast", "")
    if last:
        lb = db.parse_iso(last)
        if lb and (U.utcnow() - lb).total_seconds() < 86400:
            await call.answer(S.S["admin_broadcast_cooldown"], show_alert=True)
            return
    await state.set_state(st.AdminBroadcastText.text)
    await call.message.answer(S.S["admin_broadcast_enter"])  # type: ignore[union-attr]
    await call.answer()


@router.message(StateFilter(st.AdminBroadcastText.text))
async def admin_broadcast_text(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    await state.update_data(bc_text=message.text or "")
    users = await db.all_user_ids(only_active=True)
    await message.answer(
        S.S["admin_broadcast_preview"].format(text=escape(message.text or ""), n=len(users)),
        reply_markup=kb.admin_broadcast_preview_kb(),
    )


@router.callback_query(F.data == "adm:bc_send")
async def cb_bc_send(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    data = await state.get_data()
    text = data.get("bc_text")
    if not text:
        await call.answer("Сессия устарела.", show_alert=True)
        return
    text = escape(text)
    users = await db.all_user_ids(only_active=True)
    sent = err = 0
    prog_msg = await call.message.answer(S.S["admin_broadcast_progress"].format(done=0, total=len(users)))  # type: ignore[union-attr]
    import asyncio
    for i, uid in enumerate(users, 1):
        try:
            await call.bot.send_message(uid, text)  # type: ignore[attr-defined]
            sent += 1
        except Exception:
            err += 1
        if i % 50 == 0:
            try:
                await prog_msg.edit_text(S.S["admin_broadcast_progress"].format(done=i, total=len(users)))  # type: ignore[attr-defined]
            except Exception:
                pass
        await asyncio.sleep(0.05)
    await db.set_setting("last_broadcast", U.utcnow().isoformat())
    await db.log_admin(call.from_user.id, "broadcast", {"sent": sent, "errors": err})
    try:
        await prog_msg.edit_text(S.S["admin_broadcast_done"].format(sent=sent, err=err))  # type: ignore[attr-defined]
    except Exception:
        pass
    await state.clear()
    await call.answer()


# ---------- реклама

@router.callback_query(F.data == "adm:ads")
async def cb_admin_ads(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    ads = await db.active_ads()
    body = S.S["admin_ads_title"] + "\n" + S.S["admin_ads_active"].format(n=len(ads))
    if ads:
        body += "\n" + "\n".join(
            f"#{a['id']} · «{escape(a['text'] or '')}» → {escape(a['url'] or '')}" for a in ads
        )
    await call.message.answer(body, reply_markup=kb.admin_ads_kb(ads))  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data == "adm:ad_add")
async def cb_ad_add(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    await state.set_state(st.AdminAdText.text)
    await call.message.answer(S.S["admin_ad_text_enter"])  # type: ignore[union-attr]
    await call.answer()


@router.message(StateFilter(st.AdminAdText.text))
async def admin_ad_text(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    await state.update_data(ad_text=message.text or "")
    await state.set_state(st.AdminAdUrl.url)
    await message.answer(S.S["admin_ad_url_enter"])


@router.message(StateFilter(st.AdminAdUrl.url))
async def admin_ad_url(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    url = (message.text or "").strip()
    if not (url.startswith("http://") or url.startswith("https://")):
        await message.answer(S.S["admin_ad_url_bad"])
        return
    data = await state.get_data()
    await db.add_ad(data["ad_text"], url)
    await db.log_admin(message.from_user.id, "add_ad", {"text": data["ad_text"], "url": url})
    await message.answer(S.S["admin_ad_added"])
    await state.clear()


@router.callback_query(F.data.startswith("adm:ad_del:"))
async def cb_ad_del(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    aid = int(call.data.split(":")[2])
    await db.delete_ad(aid)
    await db.log_admin(call.from_user.id, "del_ad", {"ad": aid})
    await call.answer(S.S["admin_ad_deleted"])


# ---------- выдача подписки

@router.callback_query(F.data == "adm:grant")
async def cb_admin_grant(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    await state.set_state(st.AdminGrantUserId.user_id)
    await call.message.answer(S.S["admin_grant_enter_id"])  # type: ignore[union-attr]
    await call.answer()


@router.message(StateFilter(st.AdminGrantUserId.user_id))
async def admin_grant_user(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    try:
        tg_id = int((message.text or "").strip())
    except ValueError:
        await message.answer("Нужно число tg_id.")
        return
    user = await db.get_user_by_tg_id(tg_id)
    if not user:
        await message.answer(S.S["admin_grant_user_not_found"])
        return
    await state.update_data(grant_user_id=user["id"], grant_tg_id=tg_id)
    await state.set_state(st.AdminGrantDays.days)
    await message.answer(S.S["admin_grant_enter_days"])


@router.message(StateFilter(st.AdminGrantDays.days))
async def admin_grant_days(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    try:
        days = int((message.text or "").strip())
    except ValueError:
        await message.answer(S.S["admin_grant_days_bad"])
        return
    if not (1 <= days <= 365):
        await message.answer(S.S["admin_grant_days_bad"])
        return
    data = await state.get_data()
    await db.add_premium_days(data["grant_user_id"], days)
    await db.add_payment(data["grant_tg_id"], days * 10, "premium_grant")
    await db.log_admin(message.from_user.id, "grant", {"user": data["grant_tg_id"], "days": days})
    try:
        await message.bot.send_message(data["grant_tg_id"], S.S["admin_grant_done_user"].format(days=days))  # type: ignore[attr-defined]
    except Exception:
        pass
    user = await db.get_user_by_tg_id(data["grant_tg_id"])
    await message.answer(S.S["admin_grant_done_admin"].format(user=user["username"] or "без username",
                                                              tg_id=data["grant_tg_id"], days=days))
    await state.clear()


# ---------- баны

@router.callback_query(F.data == "adm:bans")
async def cb_admin_bans(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    bans = await db.list_bans()
    body = S.S["admin_bans_title"].format(n=len(bans))
    if bans:
        body += "\n" + "\n".join(
            f"tg_id {b['tg_id']} · {b['until'] or 'навсегда'} · {escape(b['reason'] or '—')}" for b in bans
        )
    await call.message.answer(body, reply_markup=kb.admin_bans_kb(bans))  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("adm:unban:"))
async def cb_unban(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    tg_id = int(call.data.split(":")[2])
    await db.remove_ban(tg_id)
    await db.log_admin(call.from_user.id, "unban", {"tg_id": tg_id})
    await call.answer(S.S["admin_ban_unbanned"])


@router.callback_query(F.data == "adm:ban_add")
async def cb_ban_add(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    await state.set_state(st.AdminBanUserId.user_id)
    await call.message.answer(S.S["admin_ban_enter_id"])  # type: ignore[union-attr]
    await call.answer()


@router.message(StateFilter(st.AdminBanUserId.user_id))
async def admin_ban_user(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    try:
        tg_id = int((message.text or "").strip())
    except ValueError:
        await message.answer("Нужно число tg_id.")
        return
    if tg_id == message.from_user.id:
        await message.answer(S.S["admin_ban_self_fail"])
        return
    await state.update_data(ban_tg_id=tg_id)
    await state.set_state(st.AdminBanReason.reason)
    await message.answer(S.S["admin_ban_enter_reason"])


@router.message(StateFilter(st.AdminBanReason.reason))
async def admin_ban_reason(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    await state.update_data(ban_reason=message.text or "")
    await state.set_state(st.AdminBanDays.days)
    await message.answer(S.S["admin_ban_enter_days"])


@router.message(StateFilter(st.AdminBanDays.days))
async def admin_ban_days(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    try:
        days = int((message.text or "").strip())
    except ValueError:
        await message.answer(S.S["admin_ban_days_bad"])
        return
    if days < 0:
        await message.answer(S.S["admin_ban_days_bad"])
        return
    data = await state.get_data()
    reason = data.get("ban_reason", "")
    until = U.utcnow() + timedelta(days=days) if days > 0 else None
    await db.set_ban(data["ban_tg_id"], reason, until.isoformat() if until else None)
    await db.log_admin(message.from_user.id, "ban", {"tg_id": data["ban_tg_id"], "reason": reason, "days": days})
    try:
        await message.bot.send_message(data["ban_tg_id"], S.S["admin_ban_user"].format(reason=escape(reason)))  # type: ignore[attr-defined]
    except Exception:
        pass
    await message.answer(S.S["admin_ban_banned"])
    await state.clear()


# ---------- карточка юзера

async def _user_card(tg_id: int) -> tuple[str, object] | None:
    user = await db.get_user_by_tg_id(tg_id)
    if not user:
        return None
    refs = await db.count_refs(user["id"])
    sent = await db.messages_sent_by_user(tg_id)
    received = await db.messages_received_by_user(tg_id)
    rep_all = await db.reports_against(tg_id)
    rep_open = [r for r in rep_all if r["status"] == "open"]
    banned = bool(user["is_banned"]) or await db.get_ban(tg_id) is not None
    premium_txt = U.premium_until_text(user) if U.has_premium(user) else "неактивна"
    text = (
        S.S["admin_user_card_title"].format(user=escape(user["username"]) if user["username"] else "без username", tg_id=tg_id) + "\n" +
        S.S["admin_user_card"].format(
            premium=premium_txt, reveals=user["reveal_left"], refs=refs,
            sent=sent, received=received, reports=len(rep_all), open=len(rep_open),
            banned="да" if banned else "нет",
        )
    )
    return text, kb.admin_user_card_kb(tg_id)


@router.message(Command("user"))
async def cmd_user(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    args = (message.text or "").split()
    if len(args) < 2:
        await message.answer("Использование: /user <tg_id>")
        return
    try:
        tg_id = int(args[1])
    except ValueError:
        await message.answer("Нужно число tg_id.")
        return
    card = await _user_card(tg_id)
    if not card:
        await message.answer(S.S["admin_user_not_found"])
        return
    await message.answer(card[0], reply_markup=card[1])


@router.callback_query(F.data == "adm:user")
async def cb_admin_user_btn(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    await state.set_state(st.AdminUserLookup.user_id)
    await call.message.answer(S.S["admin_user_enter_id"])  # type: ignore[union-attr]
    await call.answer()


@router.message(StateFilter(st.AdminUserLookup.user_id))
async def admin_user_lookup(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    try:
        tg_id = int((message.text or "").strip())
    except ValueError:
        await message.answer("Нужно число tg_id.")
        return
    await state.clear()
    card = await _user_card(tg_id)
    if not card:
        await message.answer(S.S["admin_user_not_found"])
        return
    await message.answer(card[0], reply_markup=card[1])


@router.callback_query(F.data.startswith("adm:u_ban:"))
async def cb_u_ban(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    tg_id = int(call.data.split(":")[2])
    if tg_id == call.from_user.id:  # type: ignore[arg-type]
        await call.answer(S.S["admin_ban_self_fail"])
        return
    await state.update_data(ban_tg_id=tg_id)
    await state.set_state(st.AdminBanReason.reason)
    await call.message.answer(S.S["admin_ban_enter_reason"])  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("adm:u_grant:"))
async def cb_u_grant(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    tg_id = int(call.data.split(":")[2])
    user = await db.get_user_by_tg_id(tg_id)
    if not user:
        await call.answer(S.S["admin_grant_user_not_found"])
        return
    await state.update_data(grant_user_id=user["id"], grant_tg_id=tg_id)
    await state.set_state(st.AdminGrantDays.days)
    await call.message.answer(S.S["admin_grant_enter_days"])  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("adm:u_dm:"))
async def cb_u_dm(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    tg_id = int(call.data.split(":")[2])
    await state.update_data(dm_tg_id=tg_id)
    await state.set_state(st.AdminDmText.text)
    await call.message.answer(S.S["admin_dm_enter_text"])  # type: ignore[union-attr]
    await call.answer()


@router.message(StateFilter(st.AdminDmText.text))
async def admin_dm_text(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    data = await state.get_data()
    dm_tg_id = data.get("dm_tg_id")
    if dm_tg_id is None:
        await message.answer("Сессия устарела.")
        await state.clear()
        return
    try:
        await message.bot.send_message(dm_tg_id, f"{S.S['admin_dm_from_admin']}\n{escape(message.text or '')}")  # type: ignore[attr-defined]
    except Exception:
        await message.answer("Не удалось отправить.")
        await state.clear()
        return
    await db.log_admin(message.from_user.id, "dm", {"tg_id": data["dm_tg_id"]})
    await message.answer(S.S["admin_dm_sent"])
    await state.clear()


@router.callback_query(F.data.startswith("adm:u_wipe:"))
async def cb_u_wipe(call: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    tg_id = int(call.data.split(":")[2])
    if tg_id == call.from_user.id:  # type: ignore[arg-type]
        await call.answer(S.S["admin_wipe_self_fail"])
        return
    await state.update_data(wipe_tg_id=tg_id)
    await call.message.answer(S.S["admin_wipe_confirm"], reply_markup=kb.admin_confirm_kb("wipe_do", str(tg_id)))  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("adm:wipe_do:"))
async def cb_wipe_do(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    tg_id = int(call.data.split(":")[2])
    await db.wipe_user(tg_id)
    await db.log_admin(call.from_user.id, "wipe", {"tg_id": tg_id})
    await call.answer(S.S["admin_wipe_done"])


# ---------- лог

@router.callback_query(F.data == "adm:log")
async def cb_admin_log(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()
        return
    rows = await db.admin_log(100)
    if not rows:
        await call.message.answer(S.S["admin_log_empty"])  # type: ignore[union-attr]
    else:
        lines = []
        for r in rows:
            lines.append(S.S["admin_log_item"].format(
                date=escape(str(r["created_at"])[:16]),
                admin=r["admin_id"] or "?",
                action=escape(str(r["action"] or "")),
                payload=escape(str(r["payload"] or "{}")),
            ))
        await call.message.answer(S.S["admin_log_title"] + "\n" + "\n".join(lines))  # type: ignore[union-attr]
    await call.answer()


@router.callback_query(F.data.startswith("adm:"))
async def cb_admin_not_admin(call: CallbackQuery) -> None:
    if not _is_admin(call.from_user.id):  # type: ignore[arg-type]
        await call.answer()


# ================================================================ shortcuts

@router.message(Command("ban"))
async def cmd_ban(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("/ban <tg_id> [причина] [7d|30d| навсегда]")
        return
    try:
        tg_id = int(parts[1])
    except ValueError:
        await message.answer("tg_id — число.")
        return
    # последние токены могут быть сроком: 7d, 30d или слово "навсегда"
    days = 0
    reason_parts = parts[2:]
    if reason_parts:
        last = reason_parts[-1].lower()
        if last == "навсегда":
            days = 0
            reason_parts = reason_parts[:-1]
        elif last.endswith("d"):
            try:
                days = int(last[:-1])
            except ValueError:
                days = 0
            else:
                reason_parts = reason_parts[:-1]
    reason = " ".join(reason_parts) if reason_parts else "бан администратора"
    until = U.utcnow() + timedelta(days=days) if days > 0 else None
    await db.set_ban(tg_id, reason, until.isoformat() if until else None)
    await db.log_admin(message.from_user.id, "ban", {"tg_id": tg_id, "reason": reason, "days": days})
    try:
        await message.bot.send_message(tg_id, S.S["admin_ban_user"].format(reason=escape(reason)))  # type: ignore[attr-defined]
    except Exception:
        pass
    await message.answer("Забанен.")


@router.message(Command("unban"))
async def cmd_unban(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("/unban <tg_id>")
        return
    try:
        tg_id = int(parts[1])
    except ValueError:
        await message.answer("tg_id — число.")
        return
    await db.remove_ban(tg_id)
    await db.log_admin(message.from_user.id, "unban", {"tg_id": tg_id})
    await message.answer("Разбанен.")


@router.message(Command("grant"))
async def cmd_grant(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 3:
        await message.answer("/grant <tg_id> <days>")
        return
    try:
        tg_id = int(parts[1]); days = int(parts[2])
    except ValueError:
        await message.answer("Числа.")
        return
    if not (1 <= days <= 365):
        await message.answer(S.S["admin_grant_days_bad"])
        return
    user = await db.get_user_by_tg_id(tg_id)
    if not user:
        await message.answer("Пользователь не найден.")
        return
    await db.add_premium_days(user["id"], days)
    await db.add_payment(tg_id, days * 10, "premium_grant")
    await db.log_admin(message.from_user.id, "grant", {"user": tg_id, "days": days})
    try:
        await message.bot.send_message(tg_id, S.S["admin_grant_done_user"].format(days=days))  # type: ignore[attr-defined]
    except Exception:
        pass
    await message.answer("Выдано.")


@router.message(Command("revoke"))
async def cmd_revoke(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("/revoke <tg_id>")
        return
    try:
        tg_id = int(parts[1])
    except ValueError:
        await message.answer("tg_id — число.")
        return
    user = await db.get_user_by_tg_id(tg_id)
    if not user:
        await message.answer("Пользователь не найден.")
        return
    await db.revoke_premium(user["id"])
    await db.log_admin(message.from_user.id, "revoke", {"tg_id": tg_id})
    await message.answer(S.S["admin_revoke_done"])


@router.message(Command("reset_reveals"))
async def cmd_reset_reveals(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("/reset_reveals <tg_id>")
        return
    try:
        tg_id = int(parts[1])
    except ValueError:
        await message.answer("tg_id — число.")
        return
    user = await db.get_user_by_tg_id(tg_id)
    if not user:
        await message.answer("Пользователь не найден.")
        return
    await db.set_reveal_left(user["id"], _reveals_per_day())
    await db.log_admin(message.from_user.id, "reset_reveals", {"tg_id": tg_id})
    await message.answer(S.S["admin_reset_reveals_done"])


@router.message(Command("dm"))
async def cmd_dm(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("/dm <tg_id> <текст>")
        return
    try:
        tg_id = int(parts[1])
    except ValueError:
        await message.answer("tg_id — число.")
        return
    try:
        await message.bot.send_message(tg_id, f"{S.S['admin_dm_from_admin']}\n{escape(parts[2])}")  # type: ignore[attr-defined]
    except Exception:
        await message.answer("Не удалось отправить.")
        return
    await db.log_admin(message.from_user.id, "dm", {"tg_id": tg_id})
    await message.answer(S.S["admin_dm_sent"])


@router.message(Command("thread"))
async def cmd_thread(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("/thread <id>")
        return
    try:
        tid = int(parts[1])
    except ValueError:
        await message.answer("id — число.")
        return
    thread = await db.get_thread(tid)
    if not thread:
        await message.answer("Тред не найден.")
        return
    msgs = await db.thread_messages(tid, limit=100)
    lines = []
    for m in msgs:
        author = "владелец" if m["from_id"] == thread["owner_id"] else "отправитель"
        lines.append(f"{author}: «{U.preview(m['text'])}»")
    await message.answer(f"Тред #{tid}\n" + ("\n".join(lines) if lines else "пусто"))


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, state: FSMContext) -> None:
    if not _is_admin(message.from_user.id):
        return
    last = await db.get_setting("last_broadcast", "")
    if last:
        lb = db.parse_iso(last)
        if lb and (U.utcnow() - lb).total_seconds() < 86400:
            await message.answer(S.S["admin_broadcast_cooldown"])
            return
    await state.set_state(st.AdminBroadcastText.text)
    await message.answer(S.S["admin_broadcast_enter"])


@router.message(Command("stats_all"))
async def cmd_stats_all(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    users = await db.count_users()
    premium = await db.count_premium()
    msgs = await db.count_messages()
    await message.answer(f"Пользователей: {users}\nПремиум: {premium}\nСообщений: {msgs}")


@router.message(Command("reports"))
async def cmd_reports(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    reports = await db.open_reports()
    if not reports:
        await message.answer("Жалоб нет.")
        return
    lines = [f"#{r['id']} · {escape(str(r['reason'] or ''))} · msg {r['message_id']}" for r in reports]
    await message.answer("\n".join(lines))


@router.message(Command("ads"))
async def cmd_ads(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    ads = await db.active_ads()
    if not ads:
        await message.answer("Рекламы нет.")
        return
    lines = [f"#{a['id']} · «{escape(a['text'] or '')}» → {escape(a['url'] or '')}" for a in ads]
    await message.answer("\n".join(lines))


@router.message(Command("payments"))
async def cmd_payments(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    rows = await db.last_payments(50)
    lines = [f"user {r['user_id']} · {r['amount']} · {r['type']}" for r in rows]
    await message.answer("\n".join(lines) if lines else "Платежей нет.")


@router.message(Command("admin_log"))
async def cmd_admin_log(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    rows = await db.admin_log(100)
    lines = [
        f"{escape(str(r['created_at'])[:16])} · {r['admin_id']} · "
        f"{escape(str(r['action'] or ''))} · {escape(str(r['payload'] or '{}'))}"
        for r in rows
    ]
    await message.answer("\n".join(lines) if lines else "Лог пуст.")


@router.message(Command("set_price"))
async def cmd_set_price(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("/set_price <stars>")
        return
    try:
        price = int(parts[1])
    except ValueError:
        await message.answer("Число.")
        return
    if price <= 0:
        await message.answer("Цена должна быть больше нуля.")
        return
    await db.set_setting("premium_price_stars", str(price))
    await db.log_admin(message.from_user.id, "set_price", {"price": price})
    await message.answer(S.S["admin_set_price_done"].format(price=price))


@router.message(Command("set_reveals"))
async def cmd_set_reveals(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("/set_reveals <n>")
        return
    try:
        n = int(parts[1])
    except ValueError:
        await message.answer("Число.")
        return
    if n < 0:
        await message.answer("Число неотрицательное.")
        return
    await db.set_setting("premium_reveals_per_day", str(n))
    await db.log_admin(message.from_user.id, "set_reveals", {"n": n})
    await message.answer(S.S["admin_set_reveals_done"].format(n=n))


@router.message(Command("maintenance"))
async def cmd_maintenance(message: Message) -> None:
    if not _is_admin(message.from_user.id):
        return
    parts = (message.text or "").split()
    if len(parts) < 2 or parts[1] not in ("on", "off"):
        await message.answer(S.S["admin_maintenance_bad"])
        return
    val = parts[1] == "on"
    await db.set_setting("maintenance", "1" if val else "0")
    await db.log_admin(message.from_user.id, "maintenance", {"on": val})
    await message.answer(S.S["admin_maintenance_on" if val else "admin_maintenance_off"])
