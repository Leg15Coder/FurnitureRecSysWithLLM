import json
import chromadb
from chromadb.utils import embedding_functions
from src.config import JSON_CATALOG_PATH, CHROMA_DB_PATH, COLLECTION_NAME, logger


def build_vector_db():
    logger.info("Инициализация ChromaDB...")
    client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))

    sentence_transformer_ef = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name="paraphrase-multilingual-MiniLM-L12-v2"
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=sentence_transformer_ef
    )

    logger.info(f"Загружаем товары из файла: {JSON_CATALOG_PATH}")
    try:
        with open(JSON_CATALOG_PATH, "r", encoding="utf-8") as f:
            catalog = json.load(f)
    except FileNotFoundError:
        logger.error("Ошибка: Файл с каталогом не найден! Сначала сгенерируй JSON.")
        return

    documents = []
    metadatas = []
    ids = []

    logger.info(f"Обработка {len(catalog)} товаров.")

    for item in catalog:
        search_text = f"Категория: {item['Категория']}. Стиль: {item['Стиль']}. Цвет: {item['Цвет']}. "
        search_text += f"Описание: {item.get('Описание', '')} "

        standard_keys = {"ID", "Категория", "Стиль", "Цвет", "Габариты", "Название", "Описание"}
        for key, value in item.items():
            if key not in standard_keys:
                search_text += f"{key}: {value}. "

        documents.append(search_text)

        metadata = {
            "name": item.get("Название", "Без названия"),
            "category": item["Категория"],
            "style": item["Стиль"],
            "color": item["Цвет"],
            "dimensions": item.get("Габариты", "")
        }
        metadatas.append(metadata)

        ids.append(item["ID"])

    logger.info("Генерируем эмбеддинги и сохраняем в базу.")
    collection.upsert(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )

    logger.info("Готово! Векторная база успешно создана.")

if __name__ == "__main__":
    build_vector_db()
