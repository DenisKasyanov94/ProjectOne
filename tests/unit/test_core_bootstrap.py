import inspect

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from src.core.database import NAMING_CONVENTION, Base
from src.core.exceptions import (
    AppError,
    ExternalServiceError,
    InfrastructureUnavailableError,
    InternalError,
    ResourceNotFoundError,
    StateConflictError,
    UpstreamTimeoutError,
    ValidationError,
)
from src.data.repositories.base_repository import BaseRepository
from src.main import create_app


def test_metadata_uses_documented_naming_convention() -> None:
    assert Base.metadata.naming_convention == NAMING_CONVENTION
    assert NAMING_CONVENTION == {
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }


def test_error_hierarchy_maps_statuses() -> None:
    assert issubclass(ResourceNotFoundError, AppError)
    assert ResourceNotFoundError.status_code == 404
    assert StateConflictError.status_code == 409
    assert ValidationError.status_code == 422
    assert ExternalServiceError.status_code == 502
    assert InfrastructureUnavailableError.status_code == 503
    assert UpstreamTimeoutError.status_code == 504
    assert InternalError.status_code == 500
    assert AppError.code
    assert InternalError.code == "internal_error"


def test_error_carries_detail_and_code_overrides() -> None:
    error = ResourceNotFoundError("Batch 1 is missing", code="batch_not_found")

    assert error.detail == "Batch 1 is missing"
    assert error.code == "batch_not_found"
    assert error.status_code == 404
    assert str(error) == "Batch 1 is missing"


def test_base_repository_never_commits() -> None:
    source = inspect.getsource(BaseRepository)

    assert "commit(" not in source
    assert ".commit" not in source


async def test_lifespan_disposes_engine_exactly_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[AsyncEngine] = []
    original_dispose = AsyncEngine.dispose

    async def counting_dispose(self: AsyncEngine, close: bool = True) -> None:
        calls.append(self)
        await original_dispose(self, close)

    monkeypatch.setattr(AsyncEngine, "dispose", counting_dispose)
    application = create_app()

    async with application.router.lifespan_context(application):
        engine = application.state.engine
        session_factory = application.state.session_factory
        assert session_factory.kw["expire_on_commit"] is False

    assert len(calls) == 1
    assert calls[0] is engine


def test_app_has_no_unversioned_api_routes() -> None:
    application = create_app()

    api_routes = [route.path for route in application.routes if route.path.startswith("/api")]
    assert all(path.startswith("/api/v1") for path in api_routes)
