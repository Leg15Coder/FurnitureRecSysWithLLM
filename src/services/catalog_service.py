from typing import Dict, Any
from src.schemas.catalog import FurnitureItem

class CatalogService:
    @staticmethod
    def build_search_document(item: FurnitureItem) -> str:
        text = f"Категория: {item.category}. Стиль: {item.style}. Цвет: {item.color}. Описание: {item.description} "
        for key, value in item.extra_fields.items():
            text += f"{key}: {value}. "
        return text

    @staticmethod
    def build_metadata(item: FurnitureItem) -> Dict[str, Any]:
        return {
            "name": item.name,
            "category": item.category,
            "style": item.style,
            "color": item.color,
            "dimensions": item.dimensions
        }
    