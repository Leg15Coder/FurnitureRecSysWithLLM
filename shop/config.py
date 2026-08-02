import logging
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
SHOP_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "shop-dev-secret-change-me")
JWT_ALGORITHM = "HS256"

SESSION_COOKIE = "shop_session"
GUEST_CART_COOKIE = "shop_guest_cart"
FLASH_COOKIE = "shop_flash"
SESSION_TTL_HOURS = 24 * 7
CONFIRM_TTL_HOURS = 24

DEV_SHOW_CONFIRMATION_LINK = os.getenv("DEV_SHOW_CONFIRMATION_LINK", "true").lower() == "true"
SITE_URL = os.getenv("SITE_URL", "http://127.0.0.1:8000")

DB_PATH = BASE_DIR / "data" / "shop.db"
CATALOG_JSON = BASE_DIR / "data" / "furniture_catalog_full.json"
PLACEHOLDER_DIR = SHOP_DIR / "static" / "img" / "items"

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "shop@furniture.local")

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("shop")
