import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any, cast

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.core.exceptions import AppError, InternalError

logger = logging.getLogger(__name__)

JSON_INVALID_ERROR_TYPE = "json_invalid"
INVALID_JSON_STATUS = 400
HTTP_EXCEPTION_CODES = {404: "not_found"}
SERVER_ERROR_THRESHOLD = 500

ExceptionHandler = Callable[[Request, Exception], Response]


def error_response(status_code: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": detail, "code": code})


def format_validation_detail(errors: Sequence[Mapping[str, Any]]) -> str:
    parts: list[str] = []
    for error in errors:
        location = ".".join(str(part) for part in error.get("loc", ()) if part != "body")
        message = str(error.get("msg", "invalid value"))
        parts.append(f"{location}: {message}" if location else message)
    return "; ".join(parts) or "Request validation failed"


def is_unparsable_body(errors: Sequence[Mapping[str, Any]]) -> bool:
    return bool(errors) and errors[0].get("type") == JSON_INVALID_ERROR_TYPE


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    if exc.status_code >= SERVER_ERROR_THRESHOLD:
        logger.warning("application error: code=%s status=%d", exc.code, exc.status_code)
    return error_response(exc.status_code, exc.code, exc.detail)


async def request_validation_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    if is_unparsable_body(errors):
        return error_response(INVALID_JSON_STATUS, "invalid_json", "Request body is not valid JSON")
    return error_response(422, "validation_failed", format_validation_detail(errors))


async def http_exception_handler(
    _request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code = HTTP_EXCEPTION_CODES.get(exc.status_code, f"http_{exc.status_code}")
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return error_response(exc.status_code, code, detail)


async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    fallback = InternalError()
    logger.error("unhandled exception: code=%s", fallback.code, exc_info=exc)
    return error_response(fallback.status_code, fallback.code, fallback.detail)


def register_exception_handlers(app: FastAPI) -> None:
    # FastAPI types handlers as (Request, Exception); concrete exception classes
    # reach these handlers through the registry, hence the narrowing casts.
    app.add_exception_handler(AppError, cast(ExceptionHandler, app_error_handler))
    app.add_exception_handler(
        RequestValidationError, cast(ExceptionHandler, request_validation_handler)
    )
    app.add_exception_handler(
        StarletteHTTPException, cast(ExceptionHandler, http_exception_handler)
    )
    app.add_exception_handler(Exception, unhandled_exception_handler)
