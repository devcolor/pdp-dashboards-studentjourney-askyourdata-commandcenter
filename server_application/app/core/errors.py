"""One JSON shape for every error the API returns:

    {"error": {"status": 404, "code": "not_found", "message": "...", "path": "/api/v1/..."}}

Unknown endpoints also get a pointer to the docs (outside production). Unexpected exceptions are
logged in full on the server and reach the client only as a generic message. A query that fails
because the dashboards' records aren't built says so, and how to build them, never the SQL error.
"""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.service_errors import ServiceError
from app.db.session import engine
from app.mock_data.cohort_records import RecordsNotBuiltError, records_built

logger = logging.getLogger(__name__)


class ErrorBody(BaseModel):
    status: int
    code: str
    message: str
    path: str
    details: list[Any] | None = None
    docs: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


def _error_code_for_status(status: int) -> str:
    """404 -> "not_found", 503 -> "service_unavailable"."""
    try:
        return HTTPStatus(status).phrase.lower().replace(" ", "_").replace("-", "_")
    except ValueError:
        return "error"


def _error_response(body: ErrorBody, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=body.status,
        content=jsonable_encoder(ErrorResponse(error=body), exclude_none=True),
        headers=headers,
    )


async def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    # Starlette raises 404 "Not Found" when no route matches; routes raise their own messages.
    no_route_matched = exc.status_code == 404 and exc.detail == "Not Found"
    message = (
        f"No endpoint matches {request.method} {request.url.path}."
        if no_route_matched
        else str(exc.detail)
    )
    body = ErrorBody(
        status=exc.status_code,
        code=_error_code_for_status(exc.status_code),
        message=message,
        path=request.url.path,
        docs=settings.docs_path if no_route_matched else None,
    )
    return _error_response(body, headers=getattr(exc, "headers", None))


async def _handle_service_error(request: Request, exc: ServiceError) -> JSONResponse:
    body = ErrorBody(
        status=exc.status_code,
        code=exc.code or _error_code_for_status(exc.status_code),
        message=str(exc),
        path=request.url.path,
        details=exc.details,
    )
    return _error_response(body)


async def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    body = ErrorBody(
        status=422,
        code="validation_error",
        message="The request was not valid. See details for each field.",
        path=request.url.path,
        # A rule written as a validator keeps its exception in the details, which JSON can't hold.
        details=jsonable_encoder(exc.errors(), custom_encoder={Exception: str}),
    )
    return _error_response(body)


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    body = ErrorBody(
        status=500,
        code="internal_error",
        message="Something went wrong on our side. Please try again.",
        path=request.url.path,
    )
    return _error_response(body)


async def _handle_records_not_built(request: Request, exc: RecordsNotBuiltError) -> JSONResponse:
    body = ErrorBody(status=503, code="records_not_built", message=str(exc), path=request.url.path)
    return _error_response(body)


async def _handle_database_error(request: Request, exc: DBAPIError) -> JSONResponse:
    """A failed query. Only now is it worth asking whether the records are there."""
    try:
        async with engine.connect() as connection:
            built = await records_built(connection)
    except DBAPIError:  # the database itself is out of reach: the generic message fits
        built = True
    if not built:
        return await _handle_records_not_built(request, RecordsNotBuiltError())
    return await _handle_unexpected_error(request, exc)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(ServiceError, _handle_service_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(RecordsNotBuiltError, _handle_records_not_built)
    app.add_exception_handler(DBAPIError, _handle_database_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
