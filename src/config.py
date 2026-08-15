import logging
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

# --- Paths ---
DATA_DIR = BASE_DIR / "data"
JSON_CATALOG_PATH = DATA_DIR / "furniture_catalog_full.json"
CHROMA_DB_PATH = DATA_DIR / "chroma_db"
DB_PATH = DATA_DIR / "shop.db"

SRC_DIR = BASE_DIR / "src"
SHOP_DIR = SRC_DIR / "shop"
PLACEHOLDER_DIR = SHOP_DIR / "static" / "img" / "items"

# --- RAG / Gemini ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
COLLECTION_NAME = "furniture_collection"

# --- Shop security ---
SECRET_KEY = os.getenv("SECRET_KEY", "shop-dev-secret-change-me")
JWT_ALGORITHM = "HS256"
SESSION_COOKIE = "shop_session"
GUEST_CART_COOKIE = "shop_guest_cart"
FLASH_COOKIE = "shop_flash"
ADMIN_COOKIE = "shop_admin"
SESSION_TTL_HOURS = 24 * 7
CONFIRM_TTL_HOURS = 24

# --- Shop behaviour ---
DEV_SHOW_CONFIRMATION_LINK = os.getenv("DEV_SHOW_CONFIRMATION_LINK", "true").lower() == "true"
SITE_URL = os.getenv("SITE_URL", "http://127.0.0.1:8000")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")

# --- Mail (SMTP) ---
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "shop@furniture.local")

# --- Contacts ---
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "shop@furniture.local")
CONTACT_PHONE = os.getenv("CONTACT_PHONE", "+7 (495) 000-00-00")
CONTACT_ADDRESS = os.getenv("CONTACT_ADDRESS", "г. Москва, ул. Мебельная, 1")
CONTACT_HOURS = os.getenv("CONTACT_HOURS", "Пн–Вс, 9:00–21:00")
CONTACT_TELEGRAM = os.getenv("CONTACT_TELEGRAM", "")
CONTACT_VK = os.getenv("CONTACT_VK", "")

# --- Payments ---
# PAYMENT_PROVIDER = "mock" | "yookassa"
PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "mock").lower()
YOOKASSA_SHOP_ID = os.getenv("YOOKASSA_SHOP_ID", "")
YOOKASSA_SECRET_KEY = os.getenv("YOOKASSA_SECRET_KEY", "")
YOOKASSA_API_URL = os.getenv("YOOKASSA_API_URL", "https://api.yookassa.ru/v3")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("app")
