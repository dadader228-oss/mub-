"""FSM-состояния."""

from aiogram.fsm.state import State, StatesGroup


class WaitingForAnonMessage(StatesGroup):
    """Пользователь пишет анонимное сообщение получателю."""
    text = State()
    confirm = State()


class WaitingForReply(StatesGroup):
    """Ответ владельцу ссылки (отправителю или получателю в треде)."""
    text = State()


class WaitingForAutoReply(StatesGroup):
    """Настройка автоответа пользователем."""
    text = State()


class AdminBroadcastText(StatesGroup):
    """Администрация: рассылка — текст."""
    text = State()


class AdminAdText(StatesGroup):
    """Администрация: реклама — текст."""
    text = State()


class AdminAdUrl(StatesGroup):
    """Администрация: реклама — URL."""
    url = State()


class AdminGrantUserId(StatesGroup):
    """Администрация: выдача подписки — tg_id."""
    user_id = State()


class AdminGrantDays(StatesGroup):
    """Администрация: выдача подписки — количество дней."""
    days = State()


class AdminBanUserId(StatesGroup):
    """Администрация: бан — tg_id."""
    user_id = State()


class AdminBanReason(StatesGroup):
    """Администрация: бан — причина."""
    reason = State()


class AdminBanDays(StatesGroup):
    """Администрация: бан — срок (0 = навсегда)."""
    days = State()


class AdminDmUserId(StatesGroup):
    """Администрация: личное сообщение — tg_id."""
    user_id = State()


class AdminDmText(StatesGroup):
    """Администрация: личное сообщение — текст."""
    text = State()


class AdminSetPrice(StatesGroup):
    """Администрация: изменение цены подписки."""
    price = State()


class AdminSetReveals(StatesGroup):
    """Администрация: изменение лимита раскрытий."""
    reveals = State()


class AdminMaintenance(StatesGroup):
    """Администрация: режим обслуживания."""
    value = State()


class AdminUserLookup(StatesGroup):
    """Администрация: карточка юзера — tg_id."""
    user_id = State()


class WaitingForLinkInput(StatesGroup):
    """Пользователь: ввод своей ссылки (резерв)."""
    link = State()
