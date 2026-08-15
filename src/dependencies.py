from fastapi import Request
from src.recommender import FurnitureRecommender

def get_recsys(request: Request) -> FurnitureRecommender:
    return request.app.state.recsys
