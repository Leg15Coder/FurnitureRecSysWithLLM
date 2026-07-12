import uuid
from typing import Annotated
from fastapi import APIRouter, HTTPException, status, Depends
from src.recommender import FurnitureRecommender
from src.schemas.catalog import FurnitureItem
from src.services.catalog_service import CatalogService
from src.dependencies import get_recsys
from src.config import logger

router = APIRouter(prefix="/api/items", tags=["Catalog"])

@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    responses={
        500: {"description": "Ошибка базы данных"}
    }
)
async def create_item(item: FurnitureItem, recsys: Annotated[FurnitureRecommender, Depends(get_recsys)]):
    item_id = str(uuid.uuid4())
    document = CatalogService.build_search_document(item)
    metadata = CatalogService.build_metadata(item)

    try:
        recsys.collection.add(ids=[item_id], documents=[document], metadatas=[metadata])
        logger.info(f"Товар {item_id} успешно добавлен в векторную базу.")
        return {"id": item_id, "message": "Товар успешно добавлен"}
    except Exception as e:
        logger.error(f"Ошибка сохранения товара: {e}")
        raise HTTPException(status_code=500, detail="Ошибка базы данных")

@router.get(
    "/{item_id}",
    responses={
        404: {"description": "Товар не найден"},
        500: {"description": "Ошибка базы данных"}
    }
)
async def get_item(item_id: str, recsys: Annotated[FurnitureRecommender, Depends(get_recsys)]):
    try:
        result = recsys.collection.get(ids=[item_id])
        if not result['ids']:
            raise HTTPException(status_code=404, detail="Товар не найден")
        return {
            "id": result['ids'][0],
            "document": result['documents'][0],
            "metadata": result['metadatas'][0]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка получения товара {item_id}: {e}")
        raise HTTPException(status_code=500, detail="Ошибка базы данных")

@router.delete(
    "/{item_id}",
    responses={
        404: {"description": "Товар не найден"},
        500: {"description": "Ошибка базы данных"}
    }
)
async def delete_item(item_id: str, recsys: Annotated[FurnitureRecommender, Depends(get_recsys)]):
    try:
        check = recsys.collection.get(ids=[item_id])
        if not check['ids']:
            raise HTTPException(status_code=404, detail="Товар не найден")

        recsys.collection.delete(ids=[item_id])
        return {"message": f"Товар {item_id} успешно удалён"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка удаления товара {item_id}: {e}")
        raise HTTPException(status_code=500, detail="Ошибка базы данных")
