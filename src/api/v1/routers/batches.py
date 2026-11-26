"""Batch endpoints (FR-005 list slice)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.schemas.batch import BatchListItem
from src.api.v1.schemas.common import Page
from src.core.database import get_session
from src.domain.services.batch_service import BatchService

router = APIRouter(prefix="/batches", tags=["batches"])

DEFAULT_OFFSET = 0
DEFAULT_LIMIT = 20
MAX_LIMIT = 100


@router.get("", response_model=Page[BatchListItem])
async def list_batches(
    session: Annotated[AsyncSession, Depends(get_session)],
    offset: Annotated[int, Query(ge=0)] = DEFAULT_OFFSET,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> Page[BatchListItem]:
    batches, total = await BatchService(session).list_batches(offset=offset, limit=limit)
    return Page[BatchListItem](
        items=[BatchListItem.model_validate(batch) for batch in batches],
        total=total,
        offset=offset,
        limit=limit,
    )
