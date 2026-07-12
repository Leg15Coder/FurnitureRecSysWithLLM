from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional


class RecommendRequest(BaseModel):
    query: str = Field(..., description="Запрос пользователя", example="Ищу тёмный диван в лофт стиле")
    top_k: int = Field(default=3, ge=1, le=10, description="Количество товаров для анализа")


class RecommendResponse(BaseModel):
    query: str
    response: str
