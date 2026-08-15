import sys
from contextlib import asynccontextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "src"))

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import config
from .catalog import generate_placeholder_images, load_catalog
from .db import init_db
from .recommendations import StoreRecommendations
from .routers import api, pages
from .routers import admin as admin_router
from .routers.pages import templates
from .services import promo as promo_service
from src.routers import catalog as src_catalog
from src.routers import recommendations as src_recommendations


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
app.include_router(admin_router.router)

app.include_router(src_catalog.router)
app.include_router(src_recommendations.router)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        if request.url.path.startswith("/api"):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        context = pages._base_context(request)
        context.update({"path": request.url.path})
        return templates.TemplateResponse(request, "404.html", context, status_code=404)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
