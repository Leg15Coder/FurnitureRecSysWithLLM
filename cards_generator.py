import os
import json
import random
import uuid
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types


load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = "gemini-3.1-flash-lite"

if not GEMINI_API_KEY:
    raise ValueError("Ключ API не найден.")

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(timeout=6000000)
)


def get_furniture_metadata(cat_num=16, style_num=16, col_num=16):
    prompt = f"""
    Сгенерируй JSON-объект с тремя массивами для мебельного магазина:
    1. "categories" - {cat_num} реалистичных категорий мебели.
    2. "styles" - {style_num} стилей интерьера.
    3. "colors" - {col_num} красивых коммерческих названий цветов.

    Верни ТОЛЬКО валидный JSON.
    """

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json")
        )

        print(f"Успешно получен ответ от {MODEL_NAME}")
        return json.loads(response.text)
    except Exception as e:
        print("Ошибка при получении метаданных:", e)
        return {
            "categories": ["Диван", "Кровать", "Шкаф", "Кресло", "Стол"],
            "styles": ["Лофт", "Сканди", "Классика"],
            "colors": ["Чёрный", "Серый", "Белый"]
        }

def process_batch(batch):
    prompt = f"""
    Я передаю тебе массив из {len(batch)} мебельных товаров - заготовок.
    Твоя задача - дополнить каждый объект логичными данными, не меняя ID, Категорию, Стиль и Цвет.

    Для каждого товара добавь:
    1. "Название" - реалистичное коммерческое название.
    2. "Габариты" - логичные и реалистичные размеры (ДxШxВ в см), подходящие именно для этой категории.
    3. "Описание" - подробное текстовое маркетинговое описание. 
    4. Дополнительные уникальные поля (от 0 до 5), подходящие конкретному товару.

    Исходные заготовки:
    {json.dumps(batch, ensure_ascii=False)}

    Верни ТОЛЬКО валидный JSON-массив дополненных объектов.
    """

    retries = 3
    for attempt in range(retries):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json")
            )
            return json.loads(response.text)
        except Exception as e:
            print(f"Ошибка в батче (попытка {attempt + 1}/{retries}): {e}")
            time.sleep(4)

    return []

def generate_furniture_catalog(n=1000, batch_size=32):
    print("Создание метаданных...")
    meta = get_furniture_metadata()
    categories = meta.get("categories", ["Диван"])
    styles = meta.get("styles", ["Лофт"])
    colors = meta.get("colors", ["Серый"])

    print(f"Формируем {n} заготовок из полученных данных...")
    base_items = []
    for _ in range(n):
        base_items.append({
            "ID": str(uuid.uuid4()),
            "Категория": random.choice(categories),
            "Стиль": random.choice(styles),
            "Цвет": random.choice(colors)
        })

    print("Отправляем батчи на генерацию габаритов и описаний...")
    final_catalog = []

    for i in range(0, n, batch_size):
        batch = base_items[i:i + batch_size]
        print(f"Обрабатываем товары с {i + 1} по {min(i + batch_size, n)}...")

        enriched_batch = process_batch(batch)
        final_catalog.extend(enriched_batch)

        time.sleep(10)

    os.makedirs("data", exist_ok=True)
    filename = "data/furniture_catalog_full-1.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(final_catalog, f, ensure_ascii=False, indent=4)

    print(f"Всё готово! Успешно сгенерировано {len(final_catalog)} товаров. Сохранено в файл {filename}")

if __name__ == "__main__":
    generate_furniture_catalog(n=100, batch_size=20)
