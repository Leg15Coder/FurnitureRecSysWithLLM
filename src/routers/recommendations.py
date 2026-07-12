from typing import Annotated
from fastapi import APIRouter, HTTPException, Depends
from src.recommender import FurnitureRecommender
from src.schemas.recommendations import RecommendRequest, RecommendResponse
from src.dependencies import get_recsys
from src.config import logger

router = APIRouter(prefix="/api/recommend", tags=["Recommendations"])

@router.post(
    "/",
    response_model=RecommendResponse,
    responses={
        500: {"description": "Внутренняя ошибка сервиса рекомендаций"}
    }
)
async def get_recommendation(req: RecommendRequest, recsys: Annotated[FurnitureRecommender, Depends(get_recsys)]):
    try:
        result = recsys.get_recommendations(
            user_query=req.query,
            context=req.context,
            top_k=req.top_k
        )

        return RecommendResponse(
            query=req.query or "Авто-подбор по истории",
            response=result["response"],
            items=result["items"]
        )
    except Exception as e:
        logger.error(f"Ошибка генерации рекомендаций: {e}")
        raise HTTPException(status_code=500, detail="Внутренняя ошибка сервиса рекомендаций")
