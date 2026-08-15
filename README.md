# 🛒 МебельСтиль — интернет-магазин мебели с ИИ-рекомендациями

Полноценный мебельный интернет-магазин поверх RAG-рекомендательной системы
(ChromaDB + Gemini). Каталог — синтетические данные из `data/furniture_catalog_full.json`,
обогащённые коммерческими атрибутами (цена, скидки, рейтинг, наличие, продажи)
и реалистичными фото, генерируемыми SDXL.

## Возможности

- **Авторизация** — регистрация по email с письмом-подтверждением (JWT-токен). В демо-режиме ссылка
  выводится в интерфейсе и API (`DEV_SHOW_CONFIRMATION_LINK=true`); при SMTP-настройках — реальная отправка.
- **Каталог и карточки товаров** — фильтры (категория, стиль, цвет, цена, наличие, скидка), поиск,
  сортировка, пагинация, «похожие товары».
- **Реалистичные изображения** — фото товаров генерируются SDXL (`stabilityai/stable-diffusion-xl-base-1.0`,
  `enable_model_cpu_offload`, работает на 8 ГБ VRAM). Если PNG нет — показывается SVG-заглушка.
- **Корзина** — гостевая (подписанная cookie) и пользовательская (SQLite), автоперенос при входе.
- **Оплата** — заказы проходят стадии `pending → paid/cancelled`. Провайдер `mock` (демо-страница)
  или **ЮKassa** (Мир / Visa / MasterCard / СБП) с вебхуком и возвратами.
- **Вкладка «Акции»** — отдельная страница `/promo` с промо-баннерами и скидочными товарами.
- **Подсказки поиска** — автодополнение в шапке (`/api/catalog/suggest`).
- **Контакты** — телефон/email/адрес из `.env` (`CONTACT_*`), страница `/contacts` с формой (SMTP).
- **Админ-панель** — `/admin` по токену `ADMIN_TOKEN`: дашборд, пользователи (бан), редактирование
  товаров (цена/остаток/бейдж/акция с сохранением в БД), генерация фото товара из админки.
- **Рекомендации ИИ** — `FurnitureRecommender` (RAG ChromaDB + Gemini `gemini-3.1-flash-lite`):
  персональный подбор, «похожие товары». Резервный подбор по метаданным при недоступности Gemini.

## Технологический стек

FastAPI · Jinja2 · SQLite · Uvicorn · Pydantic v2 · ChromaDB · SentenceTransformers · Google GenAI SDK ·
diffusers/torch (SDXL) · bcrypt/PyJWT · ЮKassa API

## Структура

```
data/                        # каталог JSON, chroma_db/, shop.db
src/
    config.py                # единый конфиг + logger (.env: ключи, SMTP, оплата, контакты)
    main.py                  # RAG API (каталог, рекомендации)
    recommender.py           # FurnitureRecommender (ChromaDB + Gemini)
    vector_store.py          # пересборка векторной базы
    schemas/                 # Pydantic-схемы RAG
    shop/
        main.py              # приложение магазина (включает RAG-роутеры)
        db.py                # SQLite: users, cart_items, orders, order_items, promos,
                             #        product_overrides, payments
        catalog.py           # каталог, фильтры, пагинация, оверрайды, image url (PNG/SVG)
        imagegen.py          # генерация фото SDXL (промпты, лок, переиспользуемый код)
        security.py          # пароли, JWT, cookie, гостевая корзина, админ-сессии
        mail.py              # SMTP / dev-режим
        routers/
            pages.py         # веб-страницы (в т.ч. /promo, /contacts, оплата)
            api.py           # REST API (JSON)
            admin.py         # админ-панель
        services/
            cart.py          # корзина
            orders.py        # заказы, история покупок
            payments.py      # оплата: mock / ЮKassa
            promo.py         # промо-баннеры
        templates/           # Jinja2-шаблоны (в т.ч. admin/, payment_mock.html)
        static/              # CSS/JS, img/items/ (SVG-заглушки и PNG-фото)
scripts/generate_images.py   # CLI-генерация фото товаров (SDXL)
run_shop.py                  # запуск магазина (uvicorn, reload)
tests/smoke_shop.py          # сквозной smoke-тест
DEV_GUIDE.md                 # ветки, слияния, развёртывание, вывод в ПРОМ
```

## Быстрый старт

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

# 1. Каталог уже лежит в data/furniture_catalog_full.json; при необходимости:
python src/vector_store.py    # индексация в ChromaDB (нужен GEMINI_API_KEY для рекомендаций)

# 2. Запуск магазина
python run_shop.py            # http://127.0.0.1:8000
```

- Swagger/OpenAPI: `http://127.0.0.1:8000/docs`
- Админ-панель: `http://127.0.0.1:8000/admin` (вход по `ADMIN_TOKEN`)

### Генерация изображений товаров (SDXL)

```bash
# Все 120 товаров (по умолчанию 1024×1024, 25 шагов, ~1.5–2 ч на RTX 5070)
.venv\Scripts\python.exe scripts\generate_images.py

# Быстрее: конкретная категория, лимит, меньший размер
.venv\Scripts\python.exe scripts\generate_images.py --category "Диваны" --limit 5 --steps 20 --width 768 --height 768

# Принудительно перегенерировать / обогащать промпты через Ollama (llama3)
.venv\Scripts\python.exe scripts\generate_images.py --overwrite --use-ollama
```

После генерации перезапустите сервер — каталог отдаст PNG вместо SVG-заглушек.

## Переменные окружения (.env)

```env
GEMINI_API_KEY=...                # ключ Gemini (рекомендации)
SECRET_KEY=random-secret          # подпись JWT/cookie
ADMIN_TOKEN=                      # вход в админ-панель /admin
DEV_SHOW_CONFIRMATION_LINK=true   # показывать ссылку подтверждения в демо-режиме
SITE_URL=http://127.0.0.1:8000    # базовый URL для ссылок и оплаты

# Почта (письма-подтверждения, сообщения с /contacts)
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=shop@furniture.local

# Контакты в футере и на /contacts
CONTACT_EMAIL=shop@furniture.local
CONTACT_PHONE=+7 (495) 000-00-00
CONTACT_ADDRESS=г. Москва, ул. Мебельная, 1
CONTACT_HOURS=Пн–Вс, 9:00–21:00
CONTACT_TELEGRAM=
CONTACT_VK=

# Оплата: mock (демо) или yookassa (Мир/Visa/СБП)
PAYMENT_PROVIDER=mock
YOOKASSA_SHOP_ID=
YOOKASSA_SECRET_KEY=
```

## API магазина

| Метод | Путь | Описание |
|---|---|---|
| POST | `/api/auth/register` | Регистрация (возвращает dev-ссылку подтверждения) |
| POST | `/api/auth/login` / `/api/auth/logout` | Вход / выход |
| GET | `/api/auth/me` | Текущий пользователь |
| GET | `/api/catalog/items` | Каталог с фильтрами и пагинацией |
| GET | `/api/catalog/items/{id}` | Товар |
| GET | `/api/catalog/filters` | Фацеты фильтров |
| GET | `/api/catalog/suggest` | Подсказки поиска |
| GET/POST/PATCH/DELETE | `/api/cart...` | Корзина (гостевая и пользовательская) |
| POST | `/api/orders` | Оформление заказа (создаёт платёж) |
| GET | `/api/orders`, `/api/orders/{id}` | Заказы |
| POST | `/api/payments/webhook` | Вебхук ЮKassa (события оплаты) |
| POST | `/api/recommendations` | ИИ-рекомендации под пользователя |
| GET | `/api/recommendations/similar/{id}` | Похожие товары |
| GET/POST/PATCH/DELETE | `/api/promos` | Промо-баннеры (запись — с `X-Admin-Token`) |

Оригинальные RAG-эндпоинты (`/api/items`, `/api/recommend`) доступны на том же сервере.

## Проверка

```bash
python tests/smoke_shop.py     # страницы, фильтры, авторизация, корзина, заказ, оплата, рекомендации
```

## Развёртывание и развитие

План слияния веток, продакшен-конфигурация и чек-лист вывода в ПРОМ — в [`DEV_GUIDE.md`](DEV_GUIDE.md).
