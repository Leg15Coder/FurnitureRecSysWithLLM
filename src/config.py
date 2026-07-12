import os
import logging
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
JSON_CATALOG_PATH = DATA_DIR / "furniture_catalog_full.json"
CHROMA_DB_PATH = DATA_DIR / "chroma_db"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
COLLECTION_NAME = "furniture_collection"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

logger = logging.getLogger("furniture_recsys")
