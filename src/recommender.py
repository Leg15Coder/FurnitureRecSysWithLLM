import json
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.utils import embedding_functions
from google import genai
from google.genai import types

from config import (
    CHROMA_DB_PATH,
    COLLECTION_NAME,
    GEMINI_API_KEY,
    logger
)

class FurnitureRecommender:
    """
    Класс рекомендательной системы мебели на базе RAG (ChromaDB + Gemini API).
    Обеспечивает смысловой поиск по каталогу и генерацию ответов.
    """

    def __init__(self) -> None:
        if not GEMINI_API_KEY:
            logger.error("Критическая ошибка: API ключ Gemini не задан в конфигурации.")
            raise ValueError("API-ключ Gemini должен быть предоставлен.")

        logger.info("Инициализация рекомендательной системы.")

        try:
            self.chroma_client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))

            self.embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="paraphrase-multilingual-MiniLM-L12-v2"
            )

            self.collection = self.chroma_client.get_collection(
                name=COLLECTION_NAME,
                embedding_function=self.embedding_function
            )
            logger.info("Успешное подключение к коллекции ChromaDB.")
        except Exception as ex:
            logger.error(f"Не удалось инициализировать ChromaDB: {ex}", exc_info=True)
            raise

        try:
            self.llm = genai.Client(
                api_key=GEMINI_API_KEY,
                http_options=types.HttpOptions(timeout=6000000)
            )

            self.config = types.GenerateContentConfig(
                system_instruction=(
                "Ты - высококлассный дизайнер интерьеров и эксперт по мебели в интернет-магазине. "
                "Твоя цель - помочь клиенту выбрать идеальный вариант на основе предложенного каталога. "
                "Будь вежливым, профессиональным и убедительным. "
            ))
            self.llm_model_name = "gemini-3.1-flash-lite"

            logger.info("Модель Gemini успешно настроена.")
        except Exception as ex:
            logger.error(f"Не удалось настроить API Gemini: {ex}", exc_info=True)
            raise

    def _retrieve_similar_items(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """
        Внутренний метод для поиска похожих товаров в векторной базе.

        Args:
            query (str): Поисковый запрос пользователя на естественном языке.
            top_k (int): Количество возвращаемых результатов.

        Returns:
            List[Dict[str, Any]]: Список словарей с данными найденных товаров.
        """
        logger.debug(f"Семантический поиск в ChromaDB по запросу: '{query}' (top_k={top_k})")
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=top_k
            )

            items = []
            if not results or not results['ids'] or len(results['ids'][0]) == 0:
                logger.warning("Поиск не дал результатов.")
                return items

            for idx in range(len(results['ids'][0])):
                item_data = {
                    "id": results['ids'][0][idx],
                    "document_text": results['documents'][0][idx] if results['documents'] else "",
                    "metadata": results['metadatas'][0][idx] if results['metadatas'] else {}
                }
                items.append(item_data)

            logger.info(f"Найдено {len(items)} релевантных товаров.")
            return items

        except Exception as ex:
            logger.error(f"Ошибка при выполнении запроса к ChromaDB: {ex}", exc_info=True)
            return []

    def _generate_response(self, user_query: str, context_items: List[Dict[str, Any]]) -> str:
        """
        Внутренний метод для сборки промпта и отправки запроса в LLM.

        Args:
            user_query (str): Запрос пользователя.
            context_items (List[Dict[str, Any]]): Список найденных товаров из БД.

        Returns:
            str: Сгенерированный ответ от модели.
        """
        if not context_items:
            return (
                "К сожалению, я не нашёл в нашем каталоге товаров, точно соответствующих вашему запросу. "
                "Попробуйте описать ваши пожелания немного по-другому, и я обязательно подберу что-то подходящее!"
            )

        catalog_context = ""
        for index, item in enumerate(context_items, 1):
            meta = item["metadata"]
            catalog_context += (
                f"Товар #{index}:\n"
                f"- ID: {item['id']}\n"
                f"- Название: {meta.get('name', 'Без названия')}\n"
                f"- Полное описание и характеристики: {item['document_text']}\n"
                f"- Габариты: {meta.get('dimensions', 'Не указаны')}\n"
                f"{'-'*32}\n"
            )

        prompt = f"""
        Клиент ищет мебель по следующему запросу: "{user_query}"

        Ниже представлены наиболее подходящие товары из нашего актуального каталога:
        {catalog_context}

        Твоя задача:
        1. Проанализируй запрос клиента и сопоставь его с предложенными товарами.
        2. Напиши краткий, чёткий, структурированный, деловой и дружелюбный ответ.
        3. Объясни клиенту, почему именно эти модели ему подойдут.
        4. Если какой-то товар подходит идеально, выдели его. Если есть нюансы (например, цвет немного отличается от запроса, но стиль совпадает), деликатно отметь это.
        5. В конце презентации каждого товара обязательно укажи его габариты и другие важные для размещения характиристики (при наличии), чтобы клиент мог сориентироваться.
        """

        logger.info("Отправка контекста и промпта в Gemini API.")
        try:
            response = self.llm.models.generate_content(
                model=self.llm_model_name,
                contents=prompt,
                config=self.config
            )
            return response.text
        except Exception as ex:
            logger.error(f"Ошибка генерации ответа через Gemini API: {ex}", exc_info=True)
            return "Извините, произошла техническая ошибка при обработке вашего запроса. Пожалуйста, попробуйте ещё раз."

    def get_recommendations(self, user_query: str, top_k: int = 8) -> str:
        """
        Публичный интерфейс системы. Принимает запрос пользователя и возвращает готовые рекомендации в виде красивого текста.

        Args:
            user_query (str): Пожелания клиента.
            top_k (int): Сколько товаров отбирать для анализа.

        Returns:
            str: Текст ответа для пользователя.
        """
        if not user_query.strip():
            return "Пожалуйста, введите ваш запрос, чтобы я мог подобрать мебель."

        matched_items = self._retrieve_similar_items(query=user_query, top_k=top_k)
        final_answer = self._generate_response(user_query=user_query, context_items=matched_items)
        return final_answer
