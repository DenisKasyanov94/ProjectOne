"""GET /api/v1/batches contract (FR-005): envelope, pagination limits.

The endpoint runs against a stub session so the HTTP contract (status codes,
JSON shape, `code` values) is checked without a live PostgreSQL.
"""

from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from src.core.database import get_session


class _EmptyScalarResult:
    def all(self) -> list[Any]:
        return []


class _EmptySession:
    async def scalars(self, _statement: Any) -> _EmptyScalarResult:
        return _EmptyScalarResult()

    async def scalar(self, _statement: Any) -> int:
        return 0


class _BrokenSession:
    async def scalars(self, _statement: Any) -> _EmptyScalarResult:
        raise SQLAlchemyError("database is down")

    async def scalar(self, _statement: Any) -> int:
        raise SQLAlchemyError("database is down")


def _override(session: Any) -> Any:
    def dependency() -> Any:
        return session

    return dependency


@pytest.fixture
async def empty_client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_session] = _override(_EmptySession())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client
    app.dependency_overrides.clear()


def assert_validation_error(response: Any) -> None:
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert isinstance(body["detail"], str)
    assert body["detail"]


async def test_positive_empty_list_returns_page_envelope(empty_client: AsyncClient) -> None:
    response = await empty_client.get("/api/v1/batches")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "offset": 0, "limit": 20}


async def test_negative_limit_above_max_returns_422(empty_client: AsyncClient) -> None:
    response = await empty_client.get("/api/v1/batches", params={"limit": 101})

    assert_validation_error(response)


async def test_negative_limit_zero_returns_422(empty_client: AsyncClient) -> None:
    response = await empty_client.get("/api/v1/batches", params={"limit": 0})

    assert_validation_error(response)


async def test_negative_negative_offset_returns_422(empty_client: AsyncClient) -> None:
    response = await empty_client.get("/api/v1/batches", params={"offset": -1})

    assert_validation_error(response)


async def test_negative_database_outage_returns_503(app: FastAPI) -> None:
    app.dependency_overrides[get_session] = _override(_BrokenSession())
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        response = await http_client.get("/api/v1/batches")
    app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json()["code"] == "service_unavailable"
