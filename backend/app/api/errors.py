"""Translates errors into HTTP responses with one shape everywhere: { "detail": "<message>" }."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.domain.errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    ForbiddenError,
    NotFoundError,
    UnavailableError,
    ValidationError,
)


class DomainErrorHandler:
    _STATUS_BY_CATEGORY: dict[type[DomainError], int] = {
        ValidationError: 422,
        AuthenticationError: 401,
        ForbiddenError: 403,
        NotFoundError: 404,
        ConflictError: 409,
        UnavailableError: 503,
    }

    def status_for(self, error: DomainError) -> int:
        # Walk the class hierarchy so subclasses inherit their category's status.
        for cls in type(error).__mro__:
            if cls in self._STATUS_BY_CATEGORY:
                return self._STATUS_BY_CATEGORY[cls]
        return 400

    def register(self, app: FastAPI) -> None:
        app.add_exception_handler(DomainError, self._handle)

    async def _handle(self, _request: Request, error: DomainError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if isinstance(error, AuthenticationError) else None
        return JSONResponse(
            status_code=self.status_for(error),
            content={"detail": error.message},
            headers=headers,
        )


class RequestValidationHandler:
    """FastAPI's own 422s (wrong types, missing fields) as one readable string, e.g.
    "tickets: Input should be a valid integer", instead of a list of error objects."""

    _LOCATIONS = {"body", "query", "path", "header", "cookie"}

    def register(self, app: FastAPI) -> None:
        app.add_exception_handler(RequestValidationError, self._handle)

    async def _handle(self, _request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": self.message_for(error)})

    def message_for(self, error: RequestValidationError) -> str:
        return "; ".join(self._describe(item) for item in error.errors())

    def _describe(self, item: dict) -> str:
        field = ".".join(str(part) for part in item["loc"] if part not in self._LOCATIONS)
        return f"{field}: {item['msg']}" if field else item["msg"]
