"""Все клавиатуры: пользовательские и админские.

Соглашения по callback_data:
  usr:<...> — пользовательские действия
  adm:<...> — админские действия (доступ только ADMIN_ID)
Ограничение Telegram — 64 байта на callback_data.
"""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from texts import S


def _kb(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=list(rows))


# ---------------------------------------------------------------- главное меню

def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=S["btn_my_link"]), KeyboardButton(text=S["btn_inbox"])],
            [KeyboardButton(text=S["btn_write"]), KeyboardButton(text=S["btn_settings"])],
            [KeyboardButton(text=S["btn_premium"]), KeyboardButton(text=S["btn_help"])],
        ],
        resize_keyboard=True,
    )


# ---------------------------------------------------------------- старт

def first_start_kb() -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["btn_my_link"], callback_data="usr:link")],
        [InlineKeyboardButton(text=S["btn_premium"], callback_data="usr:premium")],
        [InlineKeyboardButton(text=S["btn_help"], callback_data="usr:help")],
    )


# ---------------------------------------------------------------- ссылка

def my_link_kb(bot_username: str, code: str, accept: bool) -> InlineKeyboardMarkup:
    share_url = f"https://t.me/share/url?url=https://t.me/{bot_username}%3Fstart%3Du_{code}"
    return _kb(
        [InlineKeyboardButton(text=S["link_copy"], callback_data=f"usr:copy:{code}")],
        [InlineKeyboardButton(text=(S["btn_accept_off"] if accept else S["btn_accept_on"]),
                              callback_data="usr:toggle_accept")],
    )


# ---------------------------------------------------------------- deep-link (написать анонимно)

def write_start_kb(owner_tg_id: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text="✍️ Написать анонимно",
                              callback_data=f"usr:write_start:{owner_tg_id}")],
    )


def write_confirm_kb() -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text="✅ Отправить", callback_data="usr:send_ok")],
        [InlineKeyboardButton(text="✏️ Изменить", callback_data="usr:send_edit"),
         InlineKeyboardButton(text="🚫 Отмена", callback_data="usr:send_cancel")],
    )


# ---------------------------------------------------------------- входящие

def inbox_kb(threads, offset: int, total: int) -> InlineKeyboardMarkup:
    rows = []
    for t in threads:
        unread = t["unread"] or 0
        mark = f" 🟢{unread}" if unread else ""
        rows.append([
            InlineKeyboardButton(
                text=f"🎭 Аноним №{t['alias_number']}{mark}",
                callback_data=f"usr:thread:{t['id']}",
            )
        ])
    nav = []
    if offset + 20 < total:
        nav.append(InlineKeyboardButton(text=S["inbox_show_more"],
                                        callback_data=f"usr:inbox:{offset + 20}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text=S["inbox_clear"], callback_data="usr:inbox_clear")])
    return _kb(*rows)


def inbox_clear_confirm_kb() -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text="🗑 Да, удалить всё", callback_data="usr:inbox_clear_ok")],
        [InlineKeyboardButton(text="🚫 Отмена", callback_data="usr:inbox")],
    )


# ---------------------------------------------------------------- тред (получатель)

def thread_owner_kb(thread_id: int, sender_tg_id: int, is_premium: bool,
                    left: int, total: int, blocked: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=S["btn_reply"], callback_data=f"usr:reply:{thread_id}")],
    ]
    if is_premium:
        rows.append([
            InlineKeyboardButton(
                text=S["reveal_never"].format(left=left, total=total),
                callback_data=f"usr:reveal:{thread_id}",
            )
        ])
    rows.append([
        InlineKeyboardButton(
            text=(S["btn_unblock"] if blocked else S["btn_block"]),
            callback_data=f"usr:block_toggle:{thread_id}",
        ),
        InlineKeyboardButton(text=S["btn_report"], callback_data=f"usr:report:{thread_id}"),
    ])
    rows.append([InlineKeyboardButton(text="⬅️ Входящие", callback_data="usr:inbox")])
    return _kb(*rows)


# ---------------------------------------------------------------- тред (отправитель)

def thread_sender_kb(thread_id: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["btn_reply"], callback_data=f"usr:reply:{thread_id}")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="usr:menu")],
    )


# ---------------------------------------------------------------- жалоба

def report_reasons_kb(thread_id: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text="Спам", callback_data=f"usr:report_do:{thread_id}:spam")],
        [InlineKeyboardButton(text="Оскорбления", callback_data=f"usr:report_do:{thread_id}:abuse")],
        [InlineKeyboardButton(text="Скам", callback_data=f"usr:report_do:{thread_id}:scam")],
        [InlineKeyboardButton(text="Другое", callback_data=f"usr:report_do:{thread_id}:other")],
        [InlineKeyboardButton(text="🚫 Отмена", callback_data=f"usr:thread:{thread_id}")],
    )


# ---------------------------------------------------------------- настройки

def settings_kb(notifications: bool, accept: bool) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=f"{S['btn_notifications']}: {'вкл' if notifications else 'выкл'}",
                              callback_data="usr:set_notif")],
        [InlineKeyboardButton(text=f"{S['btn_accept']}: {'вкл' if accept else 'выкл'}",
                              callback_data="usr:set_accept")],
        [InlineKeyboardButton(text=S["btn_autoreply"], callback_data="usr:set_autoreply")],
        [InlineKeyboardButton(text=S["btn_language"], callback_data="usr:set_lang")],
        [InlineKeyboardButton(text=S["btn_stats"], callback_data="usr:me_stats")],
        [InlineKeyboardButton(text=S["btn_wipe"], callback_data="usr:wipe")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="usr:menu")],
    )


def wipe_confirm_kb() -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text="🗑 Удалить всё", callback_data="usr:wipe_ok")],
        [InlineKeyboardButton(text="🚫 Отмена", callback_data="usr:settings")],
    )


def autoreply_clear_kb() -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text="🗑 Отключить автоответ", callback_data="usr:set_autoreply_clear")],
    )


# ---------------------------------------------------------------- премиум

def premium_free_kb(price: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["premium_buy"].format(price=price), callback_data="usr:buy_premium")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="usr:menu")],
    )


def premium_paid_kb(price: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["premium_extend"].format(price=price), callback_data="usr:buy_premium")],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data="usr:menu")],
    )


# ---------------------------------------------------------------- реклама

def ad_kb(url: str) -> InlineKeyboardMarkup:
    return _kb([InlineKeyboardButton(text=S["ad_open"], url=url)])


# ================================================================ АДМИНКА

def admin_panel_kb(open_reports: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["admin_btn_stats"], callback_data="adm:stats"),
         InlineKeyboardButton(text=S["admin_btn_reports"].format(n=open_reports),
                              callback_data="adm:reports")],
        [InlineKeyboardButton(text=S["admin_btn_broadcast"], callback_data="adm:broadcast"),
         InlineKeyboardButton(text=S["admin_btn_ads"], callback_data="adm:ads")],
        [InlineKeyboardButton(text=S["admin_btn_grant"], callback_data="adm:grant"),
         InlineKeyboardButton(text=S["admin_btn_bans"], callback_data="adm:bans")],
        [InlineKeyboardButton(text=S["admin_btn_user"], callback_data="adm:user"),
         InlineKeyboardButton(text=S["admin_btn_log"], callback_data="adm:log")],
    )


def admin_back_kb() -> InlineKeyboardMarkup:
    return _kb([InlineKeyboardButton(text="⬅️ В админку", callback_data="adm:panel")])


def admin_stats_kb() -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["admin_btn_refresh"], callback_data="adm:stats")],
        [InlineKeyboardButton(text="⬅️ В админку", callback_data="adm:panel")],
    )


def admin_reports_list_kb(reports) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"#{r['id']} · {r['reason']}",
                                  callback_data=f"adm:report:{r['id']}")] for r in reports]
    rows.append([InlineKeyboardButton(text="⬅️ В админку", callback_data="adm:panel")])
    return _kb(*rows)


def admin_report_detail_kb(report_id: int, sender_tg: int, owner_tg: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["admin_report_ignore"], callback_data=f"adm:rep_ignore:{report_id}")],
        [InlineKeyboardButton(text=S["admin_report_warn"], callback_data=f"adm:rep_warn:{report_id}")],
        [InlineKeyboardButton(text=S["admin_report_ban_sender"],
                              callback_data=f"adm:rep_ban:{report_id}:s:{sender_tg}")],
        [InlineKeyboardButton(text=S["admin_report_ban_owner"],
                              callback_data=f"adm:rep_ban:{report_id}:o:{owner_tg}")],
        [InlineKeyboardButton(text="⬅️ К жалобам", callback_data="adm:reports")],
    )


def admin_broadcast_preview_kb() -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["admin_broadcast_send"], callback_data="adm:bc_send")],
        [InlineKeyboardButton(text=S["admin_broadcast_cancel"], callback_data="adm:panel")],
    )


def admin_ads_kb(ads) -> InlineKeyboardMarkup:
    rows = []
    for a in ads:
        rows.append([
            InlineKeyboardButton(text=f"#{a['id']} {S['admin_ad_delete']}",
                                 callback_data=f"adm:ad_del:{a['id']}"),
        ])
    rows.append([InlineKeyboardButton(text=S["admin_ad_add"], callback_data="adm:ad_add")])
    rows.append([InlineKeyboardButton(text="⬅️ В админку", callback_data="adm:panel")])
    return _kb(*rows)


def admin_bans_kb(bans) -> InlineKeyboardMarkup:
    rows = []
    for b in bans:
        rows.append([
            InlineKeyboardButton(text=f"tg_id {b['tg_id']} · {S['admin_ban_unban']}",
                                 callback_data=f"adm:unban:{b['tg_id']}"),
        ])
    rows.append([InlineKeyboardButton(text=S["admin_ban_add"], callback_data="adm:ban_add")])
    rows.append([InlineKeyboardButton(text="⬅️ В админку", callback_data="adm:panel")])
    return _kb(*rows)


def admin_user_card_kb(tg_id: int) -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text=S["admin_user_btn_ban"], callback_data=f"adm:u_ban:{tg_id}"),
         InlineKeyboardButton(text=S["admin_user_btn_grant"], callback_data=f"adm:u_grant:{tg_id}")],
        [InlineKeyboardButton(text=S["admin_user_btn_dm"], callback_data=f"adm:u_dm:{tg_id}"),
         InlineKeyboardButton(text=S["admin_user_btn_wipe"], callback_data=f"adm:u_wipe:{tg_id}")],
        [InlineKeyboardButton(text="⬅️ В админку", callback_data="adm:panel")],
    )


def admin_confirm_kb(action: str, target: str, back: str = "adm:panel") -> InlineKeyboardMarkup:
    return _kb(
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"adm:{action}:{target}")],
        [InlineKeyboardButton(text="🚫 Отмена", callback_data=back)],
    )


def admin_cancel_kb() -> InlineKeyboardMarkup:
    return _kb([InlineKeyboardButton(text="🚫 Отмена", callback_data="adm:panel")])
