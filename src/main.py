from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
import uvicorn

from src.config import logger
from src.recommender import FurnitureRecommender
from src.routers import catalog, recommendations


def _hint_page(title: str, note: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; min-height: 100vh; display: grid; place-items: center;
    background: radial-gradient(700px 400px at 20% -10%, rgba(224,164,88,.12), transparent 60%), #0b0b0e;
    color: #ececef; font-family: "Segoe UI", Roboto, Arial, sans-serif; text-align: center; }}
  .card {{ max-width: 560px; padding: 40px 32px; }}
  .code {{ font-size: 92px; font-weight: 800; letter-spacing: -.04em; margin: 0;
    background: linear-gradient(120deg, #e0a458, #ececef 45%, #7cc49c);
    -webkit-background-clip: text; background-clip: text; color: transparent; }}
  h1 {{ font-size: 24px; margin: 10px 0 8px; }}
  p {{ color: #9d9da8; line-height: 1.7; margin: 0 0 22px; }}
  code {{ background: #1a1a21; border: 1px solid #32323b; border-radius: 8px; padding: 3px 10px; color: #e0a458; }}
  a.btn {{ display: inline-block; background: #e0a458; color: #1a120a; font-weight: 700;
    text-decoration: none; padding: 12px 24px; border-radius: 999px; transition: background .2s; }}
  a.btn:hover {{ background: #eeb477; }}
  .muted {{ font-size: 13px; color: #5f5f6b; margin-top: 26px; }}
</style></head>
<body><div class="card">
  <div class="code">API</div>
  <h1>{title}</h1>
  <p>{note}</p>
  <a class="btn" href="/docs">Открыть документацию /docs</a>
  <div class="muted">Веб-интерфейс магазина запускается командой: <code>python run_shop.py</code> &rarr; http://127.0.0.1:8000</div>
</div></body></html>"""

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
async def index():
    return _hint_page(
        "Furniture RAG Core API",
        "Здесь только API-эндпоинты: <code>/api/items</code>, <code>/api/recommend</code>. "
        "Это не веб-магазин — он находится в другом приложении.",
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return HTMLResponse(
            _hint_page(
                "Запрашиваемый адрес не существует",
                f"Путь <code>{request.url.path}</code> не предусмотрен в этом API. "
                "Полный список эндпоинтов — в <a href=\"/docs\" style=\"color:#e0a458\">документации</a>.",
            ),
            status_code=404,
        )
    return HTMLResponse(_hint_page("Ошибка", str(exc.detail)), status_code=exc.status_code)


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
