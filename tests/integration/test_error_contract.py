from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from tests.probe_router import PROBE_PREFIX


def assert_error_body(response: Any, status_code: int, code: str) -> dict[str, str]:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"detail", "code"}
    assert body["code"] == code
    assert isinstance(body["detail"], str)
    assert body["detail"]
    return body


async def test_negative_unknown_path_returns_contract_not_found(client: AsyncClient) -> None:
    response = await client.get("/api/v1/unknown-path")

    body = assert_error_body(response, 404, "not_found")
    assert "unknown-path" not in body["detail"]


async def test_negative_unknown_path_outside_api_prefix(client: AsyncClient) -> None:
    response = await client.get("/unknown-path")

    assert_error_body(response, 404, "not_found")


async def test_negative_missing_field_returns_validation_error(client: AsyncClient) -> None:
    response = await client.post(f"{PROBE_PREFIX}/echo", json={})

    body = assert_error_body(response, 422, "validation_error")
    assert "name" in body["detail"]


async def test_negative_extra_field_returns_validation_error(client: AsyncClient) -> None:
    response = await client.post(f"{PROBE_PREFIX}/echo", json={"name": "ok", "unexpected": 1})

    assert_error_body(response, 422, "validation_error")


async def test_negative_blank_string_returns_validation_error(client: AsyncClient) -> None:
    response = await client.post(f"{PROBE_PREFIX}/echo", json={"name": "   "})

    assert_error_body(response, 422, "validation_error")


async def test_negative_null_value_returns_validation_error(client: AsyncClient) -> None:
    response = await client.post(f"{PROBE_PREFIX}/echo", json={"name": None})

    assert_error_body(response, 422, "validation_error")


async def test_negative_unparsable_json_returns_invalid_json(client: AsyncClient) -> None:
    response = await client.post(
        f"{PROBE_PREFIX}/echo",
        content=b'{"name": ',
        headers={"Content-Type": "application/json"},
    )

    assert_error_body(response, 400, "invalid_json")


async def test_negative_wrong_content_type_returns_invalid_json(client: AsyncClient) -> None:
    response = await client.post(
        f"{PROBE_PREFIX}/echo",
        content=b'{"name": "shift"}',
        headers={"Content-Type": "text/plain"},
    )

    assert_error_body(response, 400, "invalid_json")


async def test_negative_missing_content_type_returns_invalid_json(client: AsyncClient) -> None:
    response = await client.post(f"{PROBE_PREFIX}/echo", content=b'{"name": ')

    assert_error_body(response, 400, "invalid_json")


async def test_negative_wrong_method_returns_code(client: AsyncClient) -> None:
    response = await client.get(f"{PROBE_PREFIX}/echo")

    assert_error_body(response, 405, "http_405")


async def test_negative_domain_validation_error_returns_422(client: AsyncClient) -> None:
    response = await client.get(f"{PROBE_PREFIX}/invalid")

    body = assert_error_body(response, 422, "validation_error")
    assert "Shift end" in body["detail"]


async def test_negative_domain_error_keeps_its_code(client: AsyncClient) -> None:
    response = await client.get(f"{PROBE_PREFIX}/missing")

    assert_error_body(response, 404, "batch_not_found")


async def test_negative_state_conflict_returns_409(client: AsyncClient) -> None:
    response = await client.get(f"{PROBE_PREFIX}/conflict")

    assert_error_body(response, 409, "batch_closed")


async def test_negative_unhandled_exception_returns_internal_error(app: Any) -> None:
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        response = await http_client.get(f"{PROBE_PREFIX}/boom")

    assert_error_body(response, 500, "internal_error")
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text
    assert "probe failure" not in response.text


async def test_positive_echo_strips_whitespace(client: AsyncClient) -> None:
    response = await client.post(f"{PROBE_PREFIX}/echo", json={"name": "  shift  "})

    assert response.status_code == 200
    assert response.json() == {"name": "shift"}


@pytest.mark.parametrize("path", ["unknown-path", "unknown-path/nested"])
async def test_negative_unknown_paths_share_contract(client: AsyncClient, path: str) -> None:
    response = await client.get(f"/api/v1/{path}")

    assert_error_body(response, 404, "not_found")
