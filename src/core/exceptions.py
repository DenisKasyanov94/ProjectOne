class AppError(Exception):
    status_code: int = 500
    code: str = "internal_error"
    detail: str = "Internal server error"

    def __init__(
        self,
        detail: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        self.detail = detail or type(self).detail
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.detail)


class ValidationError(AppError):
    status_code = 422
    code = "validation_failed"
    detail = "Request validation failed"


class ResourceNotFoundError(AppError):
    status_code = 404
    code = "not_found"
    detail = "Resource not found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    detail = "Resource conflict"


class StateConflictError(ConflictError):
    code = "state_conflict"
    detail = "Operation is not allowed in the current state"


class ExternalServiceError(AppError):
    status_code = 502
    code = "external_unavailable"
    detail = "External service is unavailable"


class InfrastructureUnavailableError(AppError):
    status_code = 503
    code = "service_unavailable"
    detail = "Service is temporarily unavailable"


class UpstreamTimeoutError(AppError):
    status_code = 504
    code = "upstream_timeout"
    detail = "Upstream service did not respond in time"


class InternalError(AppError):
    status_code = 500
    code = "internal_error"
    detail = "Internal server error"
