import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any, cast

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.core.exceptions import AppError, InternalError, ValidationError

logger = logging.getLogger(__name__)

JSON_INVALID_ERROR_TYPE = "json_invalid"
MODEL_ATTRIBUTES_ERROR_TYPE = "model_attributes_type"
JSON_MEDIA_TYPE = "application/json"
JSON_MEDIA_TYPE_SUFFIX = "+json"
INVALID_JSON_STATUS = 400
# Registered generic codes for statuses that carry one; any other status uses
# the `http_<status>` fallback below.
HTTP_EXCEPTION_CODES: dict[int, str] = {404: "not_found"}
HTTP_STATUS_FALLBACK_PREFIX = "http_"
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


def is_json_content_type(request: Request) -> bool:
    content_type = request.headers.get("content-type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()
    return media_type == JSON_MEDIA_TYPE or media_type.endswith(JSON_MEDIA_TYPE_SUFFIX)


def is_unparsable_body(request: Request, errors: Sequence[Mapping[str, Any]]) -> bool:
    """Body was not parsed: broken JSON or a non-JSON/missing Content-Type."""
    if not errors:
        return False
    error_type = errors[0].get("type")
    if error_type == JSON_INVALID_ERROR_TYPE:
        return True
    return error_type == MODEL_ATTRIBUTES_ERROR_TYPE and not is_json_content_type(request)


async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    if exc.status_code >= SERVER_ERROR_THRESHOLD:
        logger.warning("application error: code=%s status=%d", exc.code, exc.status_code)
    return error_response(exc.status_code, exc.code, exc.detail)


async def request_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    if is_unparsable_body(request, errors):
        return error_response(INVALID_JSON_STATUS, "invalid_json", "Request body is not valid JSON")
    return error_response(
        ValidationError.status_code,
        ValidationError.code,
        format_validation_detail(errors),
    )


async def http_exception_handler(
    _request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code = HTTP_EXCEPTION_CODES.get(exc.status_code)
    if code is None:
        # Fallback only, not a registry code: a resource handler that raises
        # AppError must supply the documented code instead.
        code = f"{HTTP_STATUS_FALLBACK_PREFIX}{exc.status_code}"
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
