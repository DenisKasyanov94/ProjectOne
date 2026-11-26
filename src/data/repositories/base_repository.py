from collections.abc import Sequence
from typing import Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, entity_id: int) -> ModelT | None:
        return await self._session.get(self.model, entity_id)

    async def list(self, *, offset: int = 0, limit: int = 20) -> Sequence[ModelT]:
        statement = select(self.model).offset(offset).limit(limit)
        result = await self._session.scalars(statement)
        return result.all()

    async def add(self, entity: ModelT) -> ModelT:
        self._session.add(entity)
        await self._session.flush()
        return entity

    async def delete(self, entity: ModelT) -> None:
        await self._session.delete(entity)
        await self._session.flush()

    async def count(self) -> int:
        statement = select(func.count()).select_from(self.model)
        total = await self._session.scalar(statement)
        return int(total or 0)
