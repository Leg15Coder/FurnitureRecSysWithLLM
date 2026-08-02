"""Запуск интернет-магазина.

Использование:
    python run_shop.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import uvicorn  # noqa: E402

if __name__ == "__main__":
    uvicorn.run("shop.main:app", host="127.0.0.1", port=8000, reload=True)
