from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    request_id: str


class AppError(Exception):
    """Structured application error matching SPEC.md §4 error contract."""

    def __init__(
        self,
        *,
        status_code: int,
        error_code: str,
        message: str,
        request_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.request_id = request_id or str(uuid4())


def build_error_payload(
    error_code: str,
    message: str,
    request_id: str | None = None,
) -> dict[str, str]:
    return {
        "error_code": error_code,
        "message": message,
        "request_id": request_id or str(uuid4()),
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                error_code=exc.error_code,
                message=exc.message,
                request_id=exc.request_id,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first_error.get("loc", []))
        msg = first_error.get("msg", "Request validation failed.")
        detail = f"{loc}: {msg}" if loc else msg
        return JSONResponse(
            status_code=422,
            content=build_error_payload(
                error_code="VALIDATION_ERROR",
                message=detail,
            ),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                error_code=f"HTTP_{exc.status_code}",
                message=str(exc.detail),
            ),
        )
