# Telegram-бот: оплата услуг в Stars (XTR)

Простой бот на **aiogram 3** + **SQLite** для выставления счетов и приёма платежей в Telegram Stars.

## Структура

```
stars_bot/
├── main.py          # точка входа, хендлеры, FSM
├── config.py        # настройки из .env
├── db.py            # работа с SQLite
├── keyboards.py     # клавиатуры
├── utils.py         # PDF-чеки, уведомления
├── requirements.txt
├── fonts/
│   └── DejaVuSans.ttf   # шрифт для кириллицы в PDF
└── temp/            # временные PDF (создаётся автоматически)
```

## Установка

1. **Python 3.11+**

2. Установить зависимости:
   ```bash
   pip install -r requirements.txt
   ```

3. **Шрифт DejaVuSans** (обязательно для кириллицы в PDF):
   - Скачать: https://github.com/dejavu-fonts/dejavu-fonts/raw/version_2_37/ttf/DejaVuSans.ttf
   - Или: https://dejavu-fonts.github.io/
   - Положить файл `DejaVuSans.ttf` в папку `fonts/`

4. Создать файл `.env` в корне проекта:
   ```env
   BOT_TOKEN=123456:ABC-DEF...
   ADMIN_IDS=123456789,987654321
   ADMIN_CONTACT=@Tik_Takiki
   INVOICE_TIMEOUT_HOURS=24
   ```
   - `BOT_TOKEN` — токен от @BotFather
   - `ADMIN_IDS` — Telegram ID админов через запятую (первый = владелец)
   - `ADMIN_CONTACT` — username для кнопки «Связаться с админом»
   - `INVOICE_TIMEOUT_HOURS` — через сколько часов неоплаченный счёт становится expired (по умолчанию 24)

5. Запуск:
   ```bash
   python main.py
   ```

## Важно про Stars

- В `@BotFather` бот должен иметь включённые платежи (Payments).
- Для Telegram Stars `provider_token` оставляем **пустым**.
- Валюта всегда `XTR`.
- Суммы указываются в целых звёздах (1 Star = 1 unit).

## Команды

| Команда / кнопка     | Кто        | Что делает                          |
|----------------------|------------|-------------------------------------|
| /start               | все        | Меню (разное для админа и клиента)  |
| /pay или «Выставить счёт» | админ | Сценарий создания счёта             |
| /admin или «Админ-панель» | админ | Список счетов, статусы, поиск       |
| Пожертвовать         | клиент     | Invoice на произвольную сумму       |
| Оплатить по счёту    | клиент     | Список своих неоплаченных счетов    |

## Статусы счетов

- `created` — создан, ждёт оплаты
- `paid` — оплачен
- `done` — выполнен (ставит админ)
- `expired` — просрочен (фоновая задача)

## Логи

Пишутся в `bot.log` и в консоль.
