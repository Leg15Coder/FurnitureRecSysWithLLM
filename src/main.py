from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.config import logger
from src.recommender import FurnitureRecommender
from src.routers import catalog, recommendations

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Старт веб-сервера.")
    try:
        app.state.recsys = FurnitureRecommender()
        logger.info("ChromaDB и Gemini API успешно подключены к контексту.")
    except Exception as e:
        logger.critical(f"Критическая ошибка инициализации ML-компонентов: {e}")
        raise e

    yield

    logger.info("Остановка веб-сервера.")


app = FastAPI(
    title="Furniture RAG Core API",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(catalog.router)
app.include_router(recommendations.router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request, "api_hint.html", {
        "title": "Furniture RAG Core API",
        "note": "Здесь только API-эндпоинты: <code>/api/items</code>, <code>/api/recommend</code>. "
                "Это не веб-магазин — он находится в другом приложении.",
        "path": None,
    })


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return templates.TemplateResponse(request, "api_hint.html", {
            "title": "Запрашиваемый адрес не существует",
            "note": "",
            "path": request.url.path,
        }, status_code=404)
    return templates.TemplateResponse(request, "api_hint.html", {
        "title": "Ошибка",
        "note": str(exc.detail),
        "path": None,
    }, status_code=exc.status_code)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
