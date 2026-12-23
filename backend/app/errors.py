"""Every error leaves the API in one shape. PRD 13.1.

    { "error": { "code": "OVER_LOCKED", "message": "Over 13 has already started." } }

Anywhere in the backend:  raise AppError(409, "OVER_LOCKED", "Over 13 has already started.")
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from tortoise.exceptions import DBConnectionError

log = logging.getLogger(__name__)

HTTP_CODES = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}


class AppError(Exception):
    """An error we expect and want to show to the user."""

    def __init__(
        self, status: int, code: str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers  # such as {"Retry-After": "7"} for a 429


def error_response(
    status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    body = {"error": {"code": code, "message": message}}
    return JSONResponse(body, status_code=status, headers=headers)


def crash_response(error: Exception) -> JSONResponse:
    """A bug or outage we didn't expect: full details in the log, none for the user."""
    log.error("Unexpected error", exc_info=error)
    return error_response(500, "INTERNAL_ERROR", "Something went wrong. Please try again.")


def add_error_handlers(app: FastAPI) -> None:
    """Tell FastAPI which function turns each kind of error into a response."""

    @app.exception_handler(AppError)
    async def on_app_error(request: Request, error: AppError) -> JSONResponse:
        return error_response(error.status, error.code, error.message, error.headers)

    # Postgres is away. Without this, every address that needs it would answer 500
    @app.exception_handler(DBConnectionError)
    @app.exception_handler(OSError)
    @app.exception_handler(TimeoutError)
    async def on_outage(request: Request, error: Exception) -> JSONResponse:
        log.error("Database not reachable", extra={"why": repr(error)})
        return error_response(503, "MATCH_PAUSED", "Something is down. Please try again soon.")

    @app.exception_handler(RequestValidationError)
    async def on_bad_input(request: Request, error: RequestValidationError) -> JSONResponse:
        # FastAPI would send 422, but in our spec 422 means abuse.
        # Name the field and the problem, but never repeat the input: it may be a password.
        first = error.errors()[0]
        field = ".".join(part for part in first["loc"][1:] if isinstance(part, str))
        message = f"{field}: {first['msg']}" if field else first["msg"]
        return error_response(400, "INVALID_INPUT", message)

    @app.exception_handler(HTTPException)
    async def on_http_error(request: Request, error: HTTPException) -> JSONResponse:
        # Raised by FastAPI itself, for example when the address doesn't exist
        code = HTTP_CODES.get(error.status_code, "HTTP_ERROR")
        return error_response(error.status_code, code, str(error.detail), error.headers)
