from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.shared.telemetry import TRACE_ID_SCOPE_KEY


class WorkPulseError(Exception):
    status_code = 400
    code = "workpulse_error"
    headers: Mapping[str, str] | None = None

    def __init__(
        self,
        message: str = "Unexpected error",
        *,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.message = message
        self.headers = headers
        super().__init__(message)


class ForbiddenError(WorkPulseError):
    status_code = 403
    code = "forbidden"

    def __init__(self, message: str = "Not allowed") -> None:
        super().__init__(message)


class UnauthenticatedError(WorkPulseError):
    status_code = 401
    code = "unauthenticated"

    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(message)


class RateLimitedError(WorkPulseError):
    status_code = 429
    code = "rate_limited"

    def __init__(
        self,
        retry_after: int,
        message: str = "Too many requests; retry after the indicated delay",
    ) -> None:
        self.retry_after = max(1, int(retry_after))
        super().__init__(
            message,
            headers={"Retry-After": str(self.retry_after)},
        )


class DependencyUnavailableError(WorkPulseError):
    status_code = 503
    code = "dependency_unavailable"

    def __init__(
        self, message: str = "A required service is temporarily unavailable"
    ) -> None:
        super().__init__(message)


def error_response(exc: WorkPulseError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
        headers=exc.headers,
    )


def register_error_handlers(application: FastAPI) -> None:

    @application.exception_handler(WorkPulseError)
    async def _handle_workpulse_error(_: Request, exc: WorkPulseError) -> JSONResponse:
        return error_response(exc)

    @application.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        _: Request, __: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed",
                }
            },
        )

    @application.exception_handler(Exception)
    async def _handle_unexpected_error(request: Request, __: Exception) -> JSONResponse:
        response = JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "Internal server error",
                }
            },
        )
        trace_id = request.scope.get(TRACE_ID_SCOPE_KEY)
        if isinstance(trace_id, str) and trace_id:
            response.headers["X-Trace-Id"] = trace_id
        return response
