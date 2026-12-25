"""Все текстовые строки (ru). Ключи без интерполяции — форматируем в хендлерах."""

S = {
    # ---------- start / menu ----------
    "menu_hi": (
        "🎭 Некто — анонимные сообщения.\n"
        "Дай свою ссылку — получишь тайные послания.\n"
        "Перейдёшь по чужой — сможешь написать анонимно."
    ),
    "menu_main": "Главное меню. Выберите действие:",
    "btn_my_link": "🔗 Моя ссылка",
    "btn_inbox": "📥 Входящие",
    "btn_write": "✍️ Написать анонимно",
    "btn_settings": "⚙️ Настройки",
    "btn_premium": "💎 Анонка+",
    "btn_help": "❓ Помощь",

    # ---------- link ----------
    "link_show": (
        "🔗 Твоя ссылка: t.me/{bot}?start=u_{code}\n"
        "Получено анонимок: {got} · Раскрыто: {revealed}\n"
        "Копируй и отправь друзьям."
    ),
    "link_copy": "📋 Скопировать",
    "btn_accept_on": "▶️ Включить приём",
    "btn_accept_off": "⏸ Выключить приём",
    "link_not_found": "Ссылка не работает.",
    "link_own": "Это твоя ссылка 🙂 Отправь её друзьям.",
    "link_write": (
        "Напиши анонимно. Получатель не узнает, кто ты.\n"
        "Нажми «✍️ Написать анонимно», чтобы начать."
    ),
    "link_accept_off": "Он сейчас не принимает сообщения",
    "link_banned": "Нельзя отправить",

    # ---------- inbox ----------
    "inbox_title": "📥 Входящие — непрочитанные: {unread}",
    "inbox_empty": "Тут пока пусто. Пришли свою ссылку друзьям, чтобы они написали.",
    "inbox_thread": "Аноним №{n} — {msg} {unread_mark}",
    "inbox_clear": "🗑 Очистить всё",
    "inbox_show_more": "Показать ещё",
    "inbox_thread_open": "🎭 Аноним №{n}",
    "inbox_open": "Открыть",

    # ---------- thread ----------
    "thread_receive_owner": (
        "📩 Новое анонимное сообщение\n"
        "Аноним №{n}: {text}"
    ),
    "thread_sent": "✅ Отправлено анонимно",
    "thread_received": "✅ Доставлено получателю",
    "thread_conversation": "🎭 Переписка с владельцем ссылки",
    "thread_me": "Ты: «{text}»",
    "thread_them": "Он: «{text}»",
    "btn_reply": "↩️ Ответить",
    "btn_block": "🚫 Блок",
    "btn_unblock": "✅ Разблокировать",
    "btn_report": "⚠️ Жалоба",
    "thread_blocked_by_me": "Этот тред заблокирован тобой.",
    "thread_blocked_by_owner": "Тред заблокирован получателем",
    "thread_tap": "[Открыть]",

    # ---------- reveal ----------
    "reveal_never": "👁 Кто это? ({left}/{total})",
    "reveal_already": "Уже раскрыто: {username}",
    "reveal_limit_today": "Лимит на сегодня. Возвращайся завтра",
    "reveal_no_username": (
        "👁 Пользователь скрыл username. Раскрытие списано. Осталось: {left}/{total}"
    ),
    "reveal_show": (
        "👁 Отправитель: @{username}\n"
        "Осталось сегодня: {left}/{total}"
    ),

    # ---------- premium ----------
    "premium_free_title": "💎 Анонка+",
    "premium_free_text": (
        "Что даёт:\n"
        "• Без рекламы\n"
        "• Расширенная история\n"
        "• Приоритетная поддержка\n"
        "• Бейдж 💎\n\n"
        "{price} ⭐ / месяц"
    ),
    "premium_buy": "💳 Купить за {price} ⭐",
    "premium_paid": (
        "🎉 Анонка+ активирована!\n\n"
        "💎 Бонус, о котором мы не писали:\n"
        "теперь ты можешь {total} раз в день узнавать,\n"
        "кто отправил тебе анонимку.\n"
        "Кнопка «👁 Кто это?» появилась под каждым\n"
        "входящим сообщением.\n"
        "Осталось сегодня: {total}/{total}"
    ),
    "premium_active_title": "💎 Анонка+ активна",
    "premium_active_text": "До: {date}\nОсталось раскрытий сегодня: {left}/{total}",
    "premium_extend": "🔄 Продлить на 30 дней — {price} ⭐",
    "invoice_title": "Анонка+ 30 дней",
    "invoice_desc": "Месячная подписка «Анонка+» за {price} ⭐",

    # ---------- ref ----------
    "ref_help": "Приглашай друзей по реферальной ссылке и получай бонусные дни Анонка+.",
    "ref_got": (
        "Приглашённый оформил подписку — тебе начислено +{days} дней Анонка+!\n"
        "Спасибо за реферала."
    ),

    # ---------- ads ----------
    "ad_sponsored": "📣 Реклама",
    "ad_open": "Открыть",

    # ---------- settings ----------
    "settings_title": "⚙️ Настройки",
    "btn_notifications": "🔔 Уведомления",
    "btn_accept": "📥 Приём",
    "btn_autoreply": "💬 Автоответ",
    "btn_language": "🌐 Язык",
    "btn_stats": "📊 Статистика",
    "btn_wipe": "🗑 Удалить данные",
    "notifications_on": "Уведомления включены",
    "notifications_off": "Уведомления выключены",
    "accept_on": "Приём сообщений включён",
    "accept_off": "Приём сообщений выключен",
    "autoreply_set": "Автоответ сохранён: «{text}»",
    "autoreply_clear": "Автоответ отключён",
    "autoreply_enter": "Введи текст автоответа (до 200 символов):",
    "stats_me": (
        "📊 Твоя статистика\n"
        "Отправлено анонимок: {sent}\n"
        "Получено: {received}\n"
    ),
    "wipe_confirm": "Подтверди удаление всех своих данных. Действие необратимо.",
    "wiped": "Все твои данные удалены.",
    "too_long": "Слишком длинное сообщение (лимит 2000 символов)",
    "help_text": (
        "❓ Как это работает\n\n"
        "1. Пришли свою ссылку друзьям.\n"
        "2. Они пишут анонимно — ты видишь только «Аноним №N».\n"
        "3. Подписка Анонка+ убирает рекламу и расширяет возможности.\n\n"
        "/start — главное меню\n"
        "/link — моя ссылка\n"
        "/inbox — входящие\n"
        "/write — написать анонимно\n"
        "/settings — настройки\n"
        "/premium — Анонка+\n"
        "/ref — рефералы\n"
        "/stop — выключить приём\n"
        "/resume — включить приём\n"
        "/cancel — отменить действие\n"
    ),

    # ---------- admin ----------
    "admin_panel": (
        "🛠 Админ-панель\n\n"
        "Всего юзеров: {users}\n"
        "Активных 24ч: {active}\n"
        "Сообщений сегодня: {msgs}\n"
        "Подписок: {premium}"
    ),
    "admin_not_admin": "Неизвестная команда.",
    "admin_btn_stats": "📊 Статистика",
    "admin_btn_reports": "⚠️ Жалобы ({n})",
    "admin_btn_broadcast": "📢 Рассылка",
    "admin_btn_ads": "📣 Реклама",
    "admin_btn_grant": "🎁 Выдать подписку",
    "admin_btn_bans": "🚫 Баны",
    "admin_btn_user": "👤 Карточка юзера",
    "admin_btn_log": "📜 Лог действий",
    "admin_btn_refresh": "🔄 Обновить",

    # stats
    "admin_stats_title": "📊 Статистика",
    "admin_stats_users": (
        "👥 Пользователи\n"
        "  Всего: {users}\n"
        "  За 24ч: {new_24}\n"
        "  За 7д: {new_7d}"
    ),
    "admin_stats_msgs": (
        "💬 Сообщения\n"
        "  Всего: {total}\n"
        "  Сегодня: {today}\n"
        "  В среднем на юзера: {avg}"
    ),
    "admin_stats_premium": (
        "💎 Подписки\n"
        "  Активных: {active}\n"
        "  Куплено сегодня: {today}\n"
        "  Конверсия: {conv}%"
    ),
    "admin_stats_ads": (
        "📣 Реклама\n"
        "  Показов сегодня: {shown}\n"
        "  Кликов: {clicks} ({ctr}%)"
    ),
    "admin_stats_top": "Топ-5 получателей:\n{top}",

    # reports
    "admin_reports_title": "⚠️ Жалобы ({n})",
    "admin_report_item": "#{id} · {reason} · {ago} назад\n  От: {reporter}\n  На: сообщение #{msg}",
    "admin_report_open": "Открыть",
    "admin_report_detail_title": "⚠️ Жалоба #{id}",
    "admin_report_detail": (
        "Причина: {reason}\n"
        "От: @{reporter_user} (tg_id {reporter_tg})\n"
        "Получатель: @{owner_user}\n"
        "Отправитель: @{sender_user} (tg_id {sender_tg})\n\n"
        "Сообщение:\n«{text}»\n\n"
        "Контекст треда: {ctx} сообщений"
    ),
    "admin_report_ignore": "✅ Игнор",
    "admin_report_warn": "⚠️ Предупредить",
    "admin_report_ban_sender": "🚫 Бан отправителя",
    "admin_report_ban_owner": "🚫 Бан получателя",
    "admin_report_ignored": "Статус изменён на «Игнор».",
    "admin_report_warned": "Предупреждение отправлено отправителю.",
    "admin_report_banned": "Пользователь забанен.",
    "admin_reports_empty": "Открытых жалоб нет.",
    "warn_dm": "⚠️ Предупреждение: {reason}",

    # broadcast
    "admin_broadcast_enter": (
        "📢 Рассылка\n\n"
        "Отправь текст сообщения. /cancel — отмена."
    ),
    "admin_broadcast_preview": (
        "📢 Предпросмотр:\n\n"
        "{text}\n\n"
        "Получателей: {n}"
    ),
    "admin_broadcast_send": "✅ Отправить всем",
    "admin_broadcast_cancel": "🚫 Отмена",
    "admin_broadcast_progress": "Отправлено {done}/{total}…",
    "admin_broadcast_done": "Доставлено {sent}, ошибок {err}.",
    "admin_broadcast_cooldown": "Рассылку можно делать не чаще 1 раза в сутки.",
    "admin_broadcast_cancelled": "Рассылка отменена.",

    # ads
    "admin_ads_title": "📣 Реклама",
    "admin_ads_active": "Активных: {n}",
    "admin_ad_item": "#{id} · «{text}» → {url}",
    "admin_ad_delete": "🗑 Удалить",
    "admin_ad_add": "➕ Добавить",
    "admin_ad_added": "Реклама добавлена.",
    "admin_ad_deleted": "Реклама удалена.",
    "admin_ad_text_enter": "Введи текст объявления:",
    "admin_ad_url_enter": "Введи ссылку (http или https):",
    "admin_ad_url_bad": "Ссылка должна начинаться с http:// или https://",

    # grant
    "admin_grant_enter_id": "Введи tg_id пользователя:",
    "admin_grant_user_not_found": "Пользователь не найден.",
    "admin_grant_enter_days": "Введи количество дней (1–365):",
    "admin_grant_days_bad": "Дни должны быть числом от 1 до 365.",
    "admin_grant_done_user": "🎁 Тебе выдана подписка Анонка+ на {days} дней.",
    "admin_grant_done_admin": "✅ Выдано @{user} (tg_id {tg_id}) на {days} дней.",
    "admin_grant_self_fail": "Нельзя выдать подписку самому себе.",
    "admin_grant_cancelled": "Выдача подписки отменена.",

    # bans
    "admin_bans_title": "🚫 Баны ({n})",
    "admin_ban_item": "tg_id {tg_id} · {until} · {reason}",
    "admin_ban_unban": "Разбанить",
    "admin_ban_add": "➕ Забанить",
    "admin_ban_enter_id": "Введи tg_id пользователя:",
    "admin_ban_enter_reason": "Введи причину бана:",
    "admin_ban_enter_days": "Срок бана (дней, 0 = навсегда):",
    "admin_ban_days_bad": "Срок должен быть числом ≥ 0.",
    "admin_ban_user": "🚫 Ты забанен. Причина: {reason}",
    "admin_ban_unbanned": "Пользователь разбанен.",
    "admin_ban_banned": "Пользователь забанен.",
    "admin_ban_self_fail": "Нельзя забанить себя.",
    "admin_ban_cancelled": "Бан отменен.",

    # user card
    "admin_user_card_title": "👤 Юзер @{user} (tg_id {tg_id})",
    "admin_user_card": (
        "Подписка: {premium}\n"
        "Раскрытий сегодня: {reveals}\n"
        "Рефов: {refs}\n"
        "Отправлено: {sent}\n"
        "Получено: {received}\n"
        "Жалоб на него: {reports} ({open} открыто)\n"
        "Забанен: {banned}"
    ),
    "admin_user_btn_ban": "🚫 Забанить",
    "admin_user_btn_grant": "🎁 Выдать подписку",
    "admin_user_btn_dm": "📨 Написать",
    "admin_user_btn_wipe": "🗑 Wipe",
    "admin_user_not_found": "Пользователь не найден.",
    "admin_user_enter_id": "Введи tg_id пользователя:",

    # wipe
    "admin_wipe_confirm": "Подтверди полное удаление данных пользователя. Действие необратимо.",
    "admin_wipe_done": "Данные пользователя удалены.",
    "admin_wipe_self_fail": "Нельзя удалить самого себя.",

    # dm
    "admin_dm_enter_id": "Введи tg_id пользователя:",
    "admin_dm_enter_text": "Введи текст сообщения:",
    "admin_dm_sent": "Сообщение отправлено.",
    "admin_dm_from_admin": "Сообщение от администратора:",
    "admin_dm_cancelled": "Отправка отменена.",

    # log
    "admin_log_title": "📜 Лог действий (последние 100)",
    "admin_log_empty": "Лог пуст.",
    "admin_log_item": "{date} · {admin} · {action} · {payload}",

    # shortcuts
    "admin_revoke_done": "Подписка пользователя отозвана.",
    "admin_reset_reveals_done": "Дневной счётчик раскрытий сброшен.",
    "admin_set_price_done": "Цена подписки изменена на {price} ⭐.",
    "admin_set_reveals_done": "Лимит раскрытий изменён на {n}.",
    "admin_maintenance_on": "Режим обслуживания включён (только чтение).",
    "admin_maintenance_off": "Режим обслуживания выключен.",
    "admin_maintenance_bad": "Используй /maintenance on или /maintenance off",
    "unknown_cmd": "Неизвестная команда.",
}
