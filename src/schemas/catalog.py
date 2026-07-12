from pydantic import BaseModel, Field
from typing import Dict


class FurnitureItem(BaseModel):
    name: str = Field(..., description="Коммерческое название товара", example="Диван Омега")
    category: str = Field(..., description="Категория мебели", example="Диван")
    style: str = Field(..., description="Стиль интерьера", example="Лофт")
    color: str = Field(..., description="Цвет товара", example="Серый меланж")
    dimensions: str = Field(..., description="Габариты (ДxШxВ)", example="200x90x85 см")
    description: str = Field(..., description="Маркетинговое описание")
    extra_fields: Dict[str, str] = Field(default_factory=dict, description="Любые дополнительные поля (строковые)")
