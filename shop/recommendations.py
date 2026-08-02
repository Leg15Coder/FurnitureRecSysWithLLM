import concurrent.futures
import sys
from typing import Any, Dict, List, Optional

from . import config
from .catalog import get_item, load_catalog
from .services import cart as cart_service
from .services import orders as orders_service


def run_with_timeout(func, *args, timeout: int = 45, **kwargs):
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        fut = ex.submit(func, *args, **kwargs)
        try:
            return fut.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            config.logger.warning("Рекомендации превысили таймаут, используется резервный подбор.")
            return None
        except Exception as e:
            config.logger.error(f"Ошибка в рекомендациях: {e}")
            return None


class StoreRecommendations:
    """Обёртка над текущей RAG-рекомендательной системой (ChromaDB + Gemini).

    Использует FurnitureRecommender как основную систему, а при сбоях
    или отсутствии ML-зависимостей переключается на метаданный резерв.
    """

    def __init__(self):
        self.recsys: Optional[Any] = None
        self.enabled = False
        sys.path.insert(0, str(config.SRC_DIR))
        try:
            from recommender import FurnitureRecommender
            self.recsys = FurnitureRecommender()
            self.enabled = True
            config.logger.info("Магазин использует основную RAG-рекомендательную систему.")
        except Exception as e:
            config.logger.warning(f"Основная рекомендательная система недоступна, включён резерв: {e}")

    def _build_context(self, user_id: Optional[int], current_cart=None):
        from schemas.recommendations import UserContext
        cart_ids = list(current_cart or []) if user_id is None else cart_service.to_context_ids(user_id)
        history = orders_service.purchase_history(user_id) if user_id else []
        return UserContext(current_cart=cart_ids, purchase_history=history)

    def _ids_to_items(self, ids: List[str], exclude_id: Optional[str] = None) -> List[Dict[str, Any]]:
        items = []
        for iid in ids:
            if exclude_id and iid == exclude_id:
                continue
            item = get_item(iid)
            if item:
                items.append(item)
        return items

    # --- Основные сценарии ---

    def get_for_user(self, user_id: Optional[int], query: str = "", top_k: int = 8) -> Dict[str, Any]:
        if self.enabled and self.recsys:
            context = self._build_context(user_id)
            result = run_with_timeout(
                self.recsys.get_recommendations,
                query, context, top_k, False,
            )
            if result and result.get("items"):
                text = self._clean_text(result.get("response", ""),
                                        "Мы подобрали для вас товары на основе вашего запроса и истории покупок.")
                return {
                    "products": self._ids_to_items([i["id"] for i in result["items"]]),
                    "text": text,
                    "source": "rag",
                }
        return self._fallback_for_user(user_id, top_k)

    def get_similar(self, item: Dict[str, Any], top_k: int = 6) -> Dict[str, Any]:
        query = " ".join([
            item.get("name", ""), item.get("category", ""),
            item.get("style", ""), item.get("color", ""),
            item.get("description", ""),
        ])
        if self.enabled and self.recsys:
            from schemas.recommendations import UserContext
            result = run_with_timeout(
                self.recsys.get_recommendations,
                query, UserContext(), top_k, True,
            )
            if result and result.get("items"):
                text = self._clean_text(result.get("response", ""),
                                        "Похожие товары, которые мы рекомендуем к вашему выбору.")
                return {
                    "products": self._ids_to_items([i["id"] for i in result["items"]], exclude_id=item["id"]),
                    "text": text,
                    "source": "rag",
                }
        return self._fallback_similar(item, top_k)

    def _clean_text(self, text: str, fallback: str) -> str:
        if not text or "техническая ошибка" in text or "Извините" in text:
            return fallback
        return text

    # --- Резервные стратегии (без ML) ---

    def _fallback_for_user(self, user_id: Optional[int], top_k: int) -> Dict[str, Any]:
        catalog = load_catalog()
        purchased = orders_service.purchase_history(user_id) if user_id else []
        bought_categories = {p["category"] for p in purchased}
        pool = [i for i in catalog if i["category"] not in bought_categories]
        pool = sorted(pool, key=lambda i: i["sales"], reverse=True)[:top_k]
        text = (
            "Популярные товары из нашего каталога: они отлично впишутся в интерьер "
            "и дополнили бы ваши прошлые покупки."
            if purchased else
            "Хиты продаж, которые выбирают наши клиенты чаще всего."
        )
        return {"products": pool, "text": text, "source": "fallback"}

    def _fallback_similar(self, item: Dict[str, Any], top_k: int) -> Dict[str, Any]:
        catalog = load_catalog()
        pool = [
            i for i in catalog
            if i["id"] != item["id"] and (i["category"] == item["category"] or i["style"] == item["style"])
        ]
        pool.sort(key=lambda i: (i["category"] == item["category"], i["style"] == item["style"], i["rating"]),
                  reverse=True)
        pool = pool[:top_k]
        return {
            "products": pool,
            "text": "Похожие товары, которые отлично дополнят ваш выбор.",
            "source": "fallback",
        }

    def get_popular(self, top_k: int = 8) -> List[Dict[str, Any]]:
        catalog = load_catalog()
        return sorted(catalog, key=lambda i: i["sales"], reverse=True)[:top_k]

    def get_promo_items(self, top_k: int = 8) -> List[Dict[str, Any]]:
        catalog = load_catalog()
        promo = [i for i in catalog if i["is_promo"]]
        promo.sort(key=lambda i: i["sales"], reverse=True)
        return promo[:top_k]
