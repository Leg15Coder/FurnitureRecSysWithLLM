from pydantic import BaseModel, Field
from typing import List, Dict, Any


class UserContext(BaseModel):
    current_cart: List[str] = Field(default_factory=list)
    purchase_history: List[Dict[str, str]] = Field(default_factory=list)


class RecommendRequest(BaseModel):
    query: str = Field(default="", description="Запрос пользователя", example="Ищу тёмный диван в лофт стиле")
    top_k: int = Field(default=4, ge=1, description="Количество товаров для анализа")
    context: UserContext = Field(default_factory=UserContext)


class RecommendedItem(BaseModel):
    id: str = Field(..., description="ID товара для добавления в корзину")
    metadata: Dict[str, Any] = Field(..., description="Характеристики товара")


class RecommendResponse(BaseModel):
    query: str
    response: str
    items: List[RecommendedItem]
