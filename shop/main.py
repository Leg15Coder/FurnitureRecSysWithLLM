import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import config
from .catalog import generate_placeholder_images, load_catalog
from .db import init_db
from .recommendations import StoreRecommendations
from .routers import api, pages
from .routers.pages import templates
from .services import promo as promo_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    catalog_items = load_catalog()
    generate_placeholder_images(catalog_items)
    promo_service.seed_promos()

    app.state.recs = StoreRecommendations()
    app.state.recsys = app.state.recs.recsys

    config.logger.info("Мебельный магазин готов: http://127.0.0.1:8000")
    yield
    config.logger.info("Мебельный магазин остановлен.")


app = FastAPI(
    title="МебельСтиль — интернет-магазин мебели",
    description="Полноценный мебельный магазин: каталог, корзина, заказы, авторизация "
                "и персональные рекомендации на базе RAG (ChromaDB + Gemini).",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(config.SHOP_DIR / "static")), name="static")

templates.env.filters["money"] = lambda v: f"{v:,.0f}".replace(",", " ")

app.include_router(api.router)
app.include_router(pages.router)

# Оригинальная RAG-рекомендательная система доступна по прежним эндпоинтам
from src.routers import catalog as src_catalog  # noqa: E402
from src.routers import recommendations as src_recommendations  # noqa: E402
app.include_router(src_catalog.router)
app.include_router(src_recommendations.router)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
