from fastapi import APIRouter

from src.api.v1.routers.batches import router as batches_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(batches_router)
