"""One error envelope for every failure. Messages are fixed text: no internals, no input."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from rag_platform.ports.errors import (
    AuthenticationError,
    AuthorizationError,
    ConfigurationError,
    ConflictError,
    EmbeddingMismatchError,
    InvalidRequestError,
    ModelTimeoutError,
    NotFoundError,
    ParseError,
    PayloadTooLargeError,
    PermanentError,
    PortError,
    TransientError,
    UnsupportedMediaError,
)

logger = logging.getLogger("rag_platform.errors")

_PORT_ERRORS: list[tuple[type[PortError], int, str, str]] = [
    (AuthenticationError, 401, "authentication_failed", "Authentication required"),
    (AuthorizationError, 403, "forbidden", "Not allowed"),
    (NotFoundError, 404, "not_found", "Not found"),
    (ConflictError, 409, "conflict", "Conflict with current state"),
    (InvalidRequestError, 422, "invalid_request", "Invalid request"),
    (UnsupportedMediaError, 415, "unsupported_media_type", "Unsupported media type"),
    (PayloadTooLargeError, 413, "payload_too_large", "The content is too large"),
    (ParseError, 422, "unprocessable_document", "The document could not be read"),
    (EmbeddingMismatchError, 422, "invalid_request", "Invalid request"),
    (ModelTimeoutError, 504, "upstream_timeout", "The model timed out"),
    (TransientError, 503, "temporarily_unavailable", "Temporarily unavailable, retry later"),
    (PermanentError, 422, "invalid_request", "Invalid request"),
    (ConfigurationError, 500, "internal_error", "Internal server error"),
]


def _request_id(request: Request) -> str:
    state = request.scope.get("state") or {}
    return str(state.get("request_id", "-"))


def _envelope(
    request: Request,
    status: int,
    code: str,
    message: str,
    extra: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    error: dict[str, object] = {"code": code, "message": message, "request_id": request_id}
    if extra:
        error.update(extra)
    response_headers = {
        "x-request-id": request_id,
        "x-content-type-options": "nosniff",
        "cache-control": "no-store",
    }
    if headers:
        response_headers.update(headers)
    return JSONResponse({"error": error}, status_code=status, headers=response_headers)


def install_error_handlers(app: FastAPI) -> None:
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled error", exc_info=exc)
        return _envelope(request, 500, "internal_error", "Internal server error")

    async def port_error(request: Request, exc: Exception) -> JSONResponse:
        for error_type, status, code, message in _PORT_ERRORS:
            if isinstance(exc, error_type):
                if status >= 500:
                    logger.error("port error", exc_info=exc)
                headers = {"www-authenticate": "Bearer"} if status == 401 else None
                return _envelope(request, status, code, message, headers=headers)
        return await unhandled(request, exc)

    async def validation_error(request: Request, exc: Exception) -> JSONResponse:
        if not isinstance(exc, RequestValidationError):
            return await unhandled(request, exc)
        details = [{"loc": list(item["loc"]), "msg": item["msg"]} for item in exc.errors()]
        return _envelope(
            request, 422, "validation_error", "Request validation failed", {"details": details}
        )

    async def http_error(request: Request, exc: Exception) -> JSONResponse:
        if not isinstance(exc, StarletteHTTPException):
            return await unhandled(request, exc)
        if exc.status_code == 413:
            return _envelope(request, 413, "payload_too_large", "The request body is too large")
        return _envelope(request, exc.status_code, f"http_{exc.status_code}", "Request failed")

    app.add_exception_handler(PortError, port_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(StarletteHTTPException, http_error)
    app.add_exception_handler(Exception, unhandled)
