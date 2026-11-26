"""Batch domain service (FR-005)."""

from collections.abc import Sequence

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import InfrastructureUnavailableError
from src.data.models.batch import Batch
from src.data.repositories.batch_repository import BatchRepository


class BatchService:
    def __init__(self, session: AsyncSession) -> None:
        self._repository = BatchRepository(session)

    async def list_batches(self, offset: int, limit: int) -> tuple[Sequence[Batch], int]:
        """Read one page of batches; database outage maps to 503 (FR-005)."""
        try:
            return await self._repository.list_page(offset=offset, limit=limit)
        except SQLAlchemyError as exc:
            raise InfrastructureUnavailableError() from exc
