import json
from typing import List, Dict, Any
import chromadb
from chromadb.utils import embedding_functions
from google import genai
from google.genai import types

from src.schemas.recommendations import UserContext
from src.config import (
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

    @staticmethod
    def __generate_prompt(**kwargs) -> str:
        prompt = f"""
        Клиент ищет мебель по следующему запросу: "{kwargs.get('user_query', "точный запрос отстутствует")}"

        Контекст клиента:
        - Уже купил ранее: {kwargs.get('history_str', "нет данных")}
        - Сейчас в корзине: {kwargs.get('cart_str', "нет данных")}

        Ниже представлены наиболее подходящие товары из нашего актуального каталога:
        {kwargs.get('catalog_context', "нет данных")}
        """

        similar = bool(kwargs.get("similar", False))

        if similar:
            prompt += """
                    Твоя задача:
                    1. Проанализируй запрос клиента и сопоставь его с предложенными товарами.
                    2. Напиши краткий, чёткий, структурированный, деловой и дружелюбный ответ.
                    3. Объясни клиенту, почему именно эти модели ему подойдут.
                    4. Если какой-то товар подходит идеально, выдели его. Если есть нюансы (например, цвет немного отличается от запроса, но стиль совпадает), деликатно отметь это.
                    5. В конце презентации каждого товара обязательно укажи его габариты и другие важные для размещения характиристики (при наличии), чтобы клиент мог сориентироваться.
                    """

        else:
            prompt += """
                    Твоя задача:
                    1. Проанализируй, что у клиента уже есть, и объясни, как новые товары дополнят его текущий интерьер.
                    2. Напиши краткий, чёткий, структурированный, деловой и дружелюбный ответ.
                    3. Объясни клиенту, почему именно эти модели ему подойдут и как они соотносятся с его прошлыми покупками.
                    """
        
        return prompt

    def _retrieve_similar_items(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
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

    def _retrieve_next_items(self, query: str, context: UserContext, top_k: int = 3) -> List[Dict[str, Any]]:
        search_query = query
        if not search_query and context.purchase_history:
            styles = list({item.get("style", "")
                           for item in context.purchase_history
                           if item.get("style")})
            style_str = ", ".join(styles) if styles else "современном"
            search_query = f"Мебель и аксессуары, дополняющие интерьер, стиль: {style_str}"
        elif not search_query:
            search_query = "Популярная и универсальная мебель для дома"

        logger.debug(f"Сформированный запрос для ChromaDB: '{search_query}'")

        bought_categories = list({item.get("category")
                                  for item in context.purchase_history
                                  if item.get("category")})

        where_filter = None
        if bought_categories:
            if len(bought_categories) == 1:
                where_filter = {"category": {"$ne": bought_categories[0]}}
            else:
                where_filter = {"category": {"$nin": bought_categories}}
            logger.info(f"Применён фильтр исключения категорий: {where_filter}")

        try:
            results = self.collection.query(
                query_texts=[search_query],
                n_results=top_k + len(context.current_cart),
                where=where_filter
            )

            items = []
            if not results or not results['ids'] or not results['ids'][0]:
                return items

            for idx in range(len(results['ids'][0])):
                item_id = results['ids'][0][idx]
                if item_id in context.current_cart:
                    continue

                items.append({
                    "id": item_id,
                    "document_text": results['documents'][0][idx] if results['documents'] else "",
                    "metadata": results['metadatas'][0][idx] if results['metadatas'] else {}
                })

            return items

        except Exception as e:
            logger.error(f"Ошибка при поиске в ChromaDB: {e}", exc_info=True)
            return []

    def _generate_response(self, user_query: str, context: UserContext, context_items: List[Dict[str, Any]], similar: bool = False) -> str:
        if not context_items:
            return "К сожалению, мы пока не смогли подобрать идеальные дополнения к вашему интерьеру."

        if context is None:
            similar = True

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

        history_str = json.dumps(context.purchase_history, ensure_ascii=False) if not similar and context.purchase_history else "Пусто"
        cart_str = f"{len(context.current_cart)} товаров" if not similar and context.current_cart else "Пусто"

        prompt = self.__generate_prompt(
            user_query=user_query,
            history_str=history_str,
            cart_str=cart_str,
            catalog_context=catalog_context,
            similar=similar
        )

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

    def get_recommendations(self, user_query: str, context: UserContext, top_k: int = 8, similar: bool = False) -> Dict[str, Any]:
        if similar and not user_query.strip():
            return {
                "response": "Пожалуйста, введите ваш запрос, чтобы я мог подобрать мебель.",
                "items": []
            }

        if similar:
            matched_items = self._retrieve_similar_items(query=user_query, top_k=top_k)
        else:
            matched_items = self._retrieve_next_items(query=user_query, context=context, top_k=top_k)
        final_answer = self._generate_response(user_query=user_query, context=context, context_items=matched_items, similar=similar)

        clean_items = []
        for item in matched_items:
            clean_items.append({
                "id": item["id"],
                "metadata": item.get("metadata", {})
            })

        return {
            "response": final_answer,
            "items": clean_items
        }
