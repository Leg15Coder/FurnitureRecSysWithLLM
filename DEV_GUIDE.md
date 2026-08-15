# Инструкция по дальнейшей разработке

Актуальная карта веток, план слияний, запуск, развёртывание и чек-лист вывода в ПРОМ.

---

## 1. Структура проекта (после рефакторинга)

```
data/                       # furniture_catalog_full.json, chroma_db/, shop.db
src/
    config.py               # Единый конфиг + logger (пути, .env, SMTP, ADMIN_TOKEN)
    main.py                 # RAG API (рекомендации, каталог) — порт 8000
    recommender.py          # FurnitureRecommender: ChromaDB + Gemini (gemini-3.1-flash-lite)
    vector_store.py         # Пересборка векторной базы (python -m src.vector_store)
    schemas/                # Pydantic-схемы RAG
    shop/                   # Веб-магазин (FastAPI + Jinja2 + SQLite)
        main.py             # Приложение магазина (включает и RAG-роутеры)
        db.py               # SQLite: users, cart_items, orders, order_items, promos
        catalog.py          # Каталог: фильтры, пагинация, svg_placeholder, _image_url
        routers/pages.py    # HTML-страницы
        routers/api.py      # REST API магазина
        static/             # CSS/JS + img/items/ (SVG-заглушки и сгенерированные PNG)
        templates/          # Jinja2-шаблоны
scripts/
    generate_images.py      # Генерация реалистичных фото товаров (SDXL, 8 ГБ VRAM)
run_shop.py                 # Запуск магазина: uvicorn src.shop.main:app (reload)
tests/smoke_shop.py         # Полный смоук-тест магазина (TestClient)
```

## 2. Ветки и план слияния

### Текущие ветки

| Ветка | Содержимое | Статус |
|---|---|---|
| `master` | Исходная база (рекомендации) | базовый |
| `feature/store-web-shop` | Веб-магазин (каталог, корзина, заказы, авторизация, промо) | готов |
| `refactor/shop-into-src` | Перенос `shop/` → `src/shop/`, единый конфиг, вынос HTML/SVG, фиксы багов | готов |
| `feature/realistic-images` | Генерация фото товаров (SDXL) + каталог отдаёт PNG | готов |
| `feature/admin-panel` | Вход по `ADMIN_TOKEN`, пользователи/товары, генерация фото из админки | готов |
| `feature/promo-tab` | Вкладка «Акции» (`/promo`) | готов |
| `feature/search-suggest` | Подсказки поиска в шапке | готов |
| `feature/contacts` | Контакты из `.env`, футер, `/contacts` | готов |
| `feature/payments` | Оплата: mock-демо или ЮKassa (Мир/Visa/СБП) | готов |

### Порядок слияния (снизу вверх, `--no-ff` для читаемой истории)

```powershell
git checkout feature/store-web-shop
git merge --no-ff refactor/shop-into-src
git merge --no-ff feature/realistic-images
```

После каждого слияния — проверка:

```powershell
.venv\Scripts\python.exe tests\smoke_shop.py
```

### Правила для новых фич

- Каждая фича — отдельная ветка **от `feature/store-web-shop`** (после слияний выше):
  ```powershell
  git checkout feature/store-web-shop
  git checkout -b feature/<имя>
  # работа + коммиты
  git checkout feature/store-web-shop
  git merge --no-ff feature/<имя>
  ```
- Ожидаемые фичи (порядок): `feature/admin-panel` (пользователи, товары, автогенерация фото),
  `feature/payments` (Мир/Visa/СБП — заглушка с переходом на реальный процессинг),
  `feature/promo-tab` (вкладка «Акции»), `feature/search-suggest` (подсказки поиска),
  `feature/contacts` (контакты в футере из env/config). Все перечисленные фичи уже готовы.
- Финал: слияние `feature/store-web-shop` в `master`, полный смоук-тест, тег релиза.
- НЕ коммитить: сгенерированные PNG (`.gitignore` → `src/shop/static/img/items/`), `.env`, `data/`.

## 3. Запуск и проверки (dev)

```powershell
# Установка зависимостей
.venv\Scripts\pip install -r requirements.txt

# Запуск магазина (включает RAG-эндпоинты)
python run_shop.py                  # http://127.0.0.1:8000

# Смоук-тест всего магазина
.venv\Scripts\python.exe tests\smoke_shop.py

# Пересборка векторной базы (после изменений каталога)
.venv\Scripts\python.exe -m src.vector_store
```

Переменные окружения (`.env`): см. секцию 5.

## 4. Генерация изображений товаров

```powershell
# Все 120 товаров (по умолчанию 1024x1024, 25 шагов, ~1.5–2 часа на RTX 5070)
.venv\Scripts\python.exe scripts\generate_images.py

# Быстрее/меньше: конкретная категория и лимит
.venv\Scripts\python.exe scripts\generate_images.py --category "Диваны" --limit 5 --steps 20 --width 768 --height 768

# Принудительно перегенерировать; обогащать промпты через локальную Ollama (llama3)
.venv\Scripts\python.exe scripts\generate_images.py --overwrite --use-ollama
```

- Модель: `stabilityai/stable-diffusion-xl-base-1.0`, `torch.float16`,
  `enable_model_cpu_offload()` (работает на 8 ГБ VRAM), VAE slicing/tiling.
- Результат: `src/shop/static/img/items/{ID}.png` (папка в `.gitignore`).
- Каталог автоматически отдаёт PNG, если файл существует, иначе SVG-заглушку
  (`_image_url` в `src/shop/catalog.py`). После генерации перезапустить сервер
  (каталог кэшируется при старте).
- Промпт строится из категории/стиля/цвета/материала/формы (словари в `scripts/generate_images.py`),
  держится < 77 токенов CLIP.

## 5. Развёртывание (prod)

### Переменные окружения (`.env`)

| Переменная | Зачем | Прод |
|---|---|---|
| `GEMINI_API_KEY` | RAG-рекомендации (Gemini) | обязательна |
| `SECRET_KEY` | JWT/подписи | задать случайную |
| `ADMIN_TOKEN` | Админ-панель | задать |
| `DEV_SHOW_CONFIRMATION_LINK` | Показывать ссылку подтверждения в dev | `false` |
| `SITE_URL` | Внешний URL сайта | `https://...` |
| `SMTP_HOST/PORT/USER/PASSWORD/FROM` | Письма (подтверждение, заказы) | задать |
| `CONTACT_EMAIL/PHONE/ADDRESS/HOURS/TELEGRAM/VK` | Контакты в футере и на /contacts | задать |
| `PAYMENT_PROVIDER` | `mock` (демо) или `yookassa` (Мир/Visa/СБП) | `mock` → `yookassa` |
| `YOOKASSA_SHOP_ID` / `YOOKASSA_SECRET_KEY` | Ключи ЮKassa для реальной оплаты | задать при выводе в прод |
| `HF_TOKEN` | Скоростные лимиты Hugging Face | желательно |

### Запуск без reload (Linux, systemd)

```
[Unit]
Description=Furniture Shop
After=network.target

[Service]
WorkingDirectory=/opt/furniture
EnvironmentFile=/opt/furniture/.env
ExecStart=/opt/furniture/.venv/bin/uvicorn src.shop.main:app --host 0.0.0.0 --port 8000 --workers 2
Restart=always

[Install]
WantedBy=multi-user.target
```

Windows: тот же `uvicorn` без `--reload` (или запуск через NSSM как службу).

### Рекомендуемая связка

- FastAPI/uvicorn → за reverse-proxy: **Nginx** (TLS, gzip, статика `/static`).
- SQLite `data/shop.db` — бэкапить по расписанию (копия файла + WAL).
- RAG (ChromaDB + sentence-transformers) работает в том же процессе — CPU, GPU не требуется
  для обслуживания (GPU нужна только при генерации картинок).
- HTTPS: Let's Encrypt (certbot) + редирект с HTTP.
- Логи uvicorn → journald/файл; следить за `app` (наш логгер).

## 6. Чек-лист вывода в ПРОМ

1. [ ] Все фичи слиты в `feature/store-web-shop`, затем в `master` (`--no-ff`).
2. [ ] `.venv\Scripts\python.exe tests\smoke_shop.py` — «ALL SMOKE TESTS PASSED».
3. [ ] Сгенерированы PNG всех 120 товаров; сервер перезапущен (каталог пересобран).
4. [ ] `.env` прод: `SECRET_KEY`, `ADMIN_TOKEN`, `SMTP_*`, `SITE_URL`, `GEMINI_API_KEY`,
      `DEV_SHOW_CONFIRMATION_LINK=false`.
5. [ ] Проверено подтверждение e-mail через SMTP (не dev-ссылка).
6. [ ] Реальная оплата: подключён процессинг (Мир/Visa/СБП) вместо заглушки; тест песочницы.
7. [ ] HTTPS (Let's Encrypt), редирект HTTP→HTTPS, бэкапы `data/shop.db`.
8. [ ] Запуск как служба/systemd с `--workers 2` и `Restart=always`.
9. [ ] Мониторинг: доступность, `GET /api/health` (если добавлен), логи RAG/ошибок.
10. [ ] Релизный тег (например, `v1.0.0`) и запись изменений в README.
