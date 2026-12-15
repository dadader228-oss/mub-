import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не задан в .env")

# Список ID админов через запятую. Первый — владелец.
ADMIN_IDS_RAW = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(x.strip()) for x in ADMIN_IDS_RAW.split(",") if x.strip()]
if not ADMIN_IDS:
    raise ValueError("ADMIN_IDS не задан в .env")

OWNER_ID = ADMIN_IDS[0]

# Контакт для кнопки "Связаться с админом"
ADMIN_CONTACT = os.getenv("ADMIN_CONTACT", "@Tik_Takiki")
ADMIN_CONTACT_LINK = f"https://t.me/{ADMIN_CONTACT.lstrip('@')}"

# Таймаут неоплаченного счёта (часы)
INVOICE_TIMEOUT_HOURS = int(os.getenv("INVOICE_TIMEOUT_HOURS", "24"))

# Пути
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "bot.db")
TEMP_DIR = os.path.join(BASE_DIR, "temp")
FONT_PATH = os.path.join(BASE_DIR, "fonts", "DejaVuSans.ttf")

os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "fonts"), exist_ok=True)
