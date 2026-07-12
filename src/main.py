from contextlib import asynccontextmanager
from fastapi import FastAPI
import uvicorn

from src.config import logger
from src.recommender import FurnitureRecommender
from src.routers import catalog, recommendations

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
    version="2.0.0",
    lifespan=lifespan
)

app.include_router(catalog.router)
app.include_router(recommendations.router)

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
