"""BatchService: pagination is passed through to the repository (FR-005)."""

from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.core.exceptions import InfrastructureUnavailableError
from src.domain.services import batch_service as batch_service_module
from src.domain.services.batch_service import BatchService


async def test_list_batches_passes_offset_and_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[int, int]] = []
    expected_batches: list[Any] = [object()]
    expected_total = 7

    class FakeBatchRepository:
        def __init__(self, _session: Any) -> None:
            self._session = _session

        async def list_page(self, offset: int, limit: int) -> tuple[list[Any], int]:
            calls.append((offset, limit))
            return expected_batches, expected_total

    monkeypatch.setattr(batch_service_module, "BatchRepository", FakeBatchRepository)
    service = BatchService(session=None)  # type: ignore[arg-type]

    batches, total = await service.list_batches(offset=5, limit=15)

    assert calls == [(5, 15)]
    assert batches == expected_batches
    assert total == expected_total


async def test_list_batches_maps_database_error_to_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BrokenBatchRepository:
        def __init__(self, _session: Any) -> None:
            self._session = _session

        async def list_page(self, offset: int, limit: int) -> tuple[list[Any], int]:
            raise SQLAlchemyError("database is down")

    monkeypatch.setattr(batch_service_module, "BatchRepository", BrokenBatchRepository)
    service = BatchService(session=None)  # type: ignore[arg-type]

    with pytest.raises(InfrastructureUnavailableError):
        await service.list_batches(offset=0, limit=20)
