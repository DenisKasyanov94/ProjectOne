"""Batch repository: read queries for the batch list (FR-005)."""

from collections.abc import Sequence

from sqlalchemy import select

from src.data.models.batch import Batch
from src.data.repositories.base_repository import BaseRepository


class BatchRepository(BaseRepository[Batch]):
    model = Batch

    async def list_page(self, offset: int, limit: int) -> tuple[Sequence[Batch], int]:
        """Return a page ordered "newest first" plus the unpaged total."""
        statement = (
            select(Batch)
            .order_by(Batch.created_at.desc(), Batch.id.desc())
            .offset(offset)
            .limit(limit)
        )
        result = await self._session.scalars(statement)
        return result.all(), await self.count()
