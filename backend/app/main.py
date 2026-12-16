import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import iter_route_contexts
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from app.api.routes import APIError, ErrorEnvelope, router
from app.db.session import close_database, retryable_transaction
from app.platform.enrollment import router as enrollment
from app.platform.identity import router as identity
from app.platform.security import CSRF_HEADER, PlatformError
from app.platform.worlds import router as worlds
from app.simulation.routes import router as simulation


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        await close_database()


app = FastAPI(
    title="Homelab Tycoon API",
    version="0.1.0",
    openapi_url="/api/v1/openapi.json",
    lifespan=lifespan,
)
app.include_router(router)
errors: dict[int | str, dict[str, Any]] = {
    code: {"model": ErrorEnvelope, "description": description}
    for code, description in {
        400: "Invalid request",
        401: "Authentication required",
        403: "Permission denied",
        404: "Context unavailable",
        405: "Method not allowed",
        409: "Version conflict",
        422: "Invalid input",
        429: "Rate limit exceeded",
        500: "Internal error",
        503: "Service unavailable",
    }.items()
}
errors[405]["headers"] = {
    "Allow": {"description": "Methods allowed by the resource", "schema": {"type": "string"}}
}
app.include_router(identity, prefix="/api/v1", responses=errors)
app.include_router(worlds, prefix="/api/v1", responses=errors)
app.include_router(enrollment, prefix="/api/v1", responses=errors)
app.include_router(simulation, prefix="/api/v1", responses=errors)


@app.exception_handler(PlatformError)
async def platform_error(
    request: Request, exc: PlatformError, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    envelope = ErrorEnvelope(
        error=APIError.model_validate(
            {
                "code": exc.code,
                "message_key": exc.message_key,
                "message_params": {},
                "details": {},
                "request_id": request.state.request_id,
            }
        )
    )
    response_headers = dict(headers or {})
    if exc.status == 401:
        response_headers.setdefault("WWW-Authenticate", "Bearer")
    return JSONResponse(envelope.model_dump(), status_code=exc.status, headers=response_headers)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError) -> JSONResponse:
    if any(error["loc"] == ("header", CSRF_HEADER) for error in exc.errors()):
        return await platform_error(
            request,
            PlatformError(
                403,
                "FORBIDDEN",
                message_key="errors.forbidden",
            ),
        )
    return await platform_error(
        request,
        PlatformError(
            422,
            "INVALID_INPUT",
            message_key="errors.invalid_input",
        ),
    )


def is_versioned(request: Request) -> bool:
    return request.url.path == "/api/v1" or request.url.path.startswith("/api/v1/")


@app.exception_handler(StarletteHTTPException)
async def routing_error(request: Request, exc: StarletteHTTPException) -> Response:
    if is_versioned(request):
        if exc.status_code == 404:
            return await platform_error(
                request,
                PlatformError(404, "NOT_FOUND", message_key="errors.not_found"),
                exc.headers,
            )
        if exc.status_code == 405:
            headers = dict(exc.headers or {})
            # Starlette generates Allow using the first partial route match.
            methods = {
                method
                for route in iter_route_contexts(request.app.router.routes)
                if route.matches(request.scope)[0] == Match.PARTIAL
                for method in route.methods or ()
            }
            if methods:
                headers = {key: value for key, value in headers.items() if key.lower() != "allow"}
                headers["Allow"] = ", ".join(sorted(methods))
            return await platform_error(
                request,
                PlatformError(405, "METHOD_NOT_ALLOWED", message_key="errors.method_not_allowed"),
                headers,
            )
    return await http_exception_handler(request, exc)


@app.exception_handler(DBAPIError)
@app.exception_handler(PoolTimeout)
async def database_error(request: Request, exc: DBAPIError | PoolTimeout) -> JSONResponse:
    if isinstance(exc, DBAPIError):
        sqlstate = getattr(exc.orig, "sqlstate", None)
        disconnected = exc.connection_invalidated or (
            isinstance(exc, OperationalError)
            and (
                sqlstate is None
                or sqlstate.startswith("08")
                or sqlstate in {"57P01", "57P02", "57P03"}
            )
        )
        if not disconnected and not retryable_transaction(exc):
            logging.getLogger(__name__).error(
                "Database operation failed (request_id=%s)", request.state.request_id
            )
            return await platform_error(
                request,
                PlatformError(500, "INTERNAL_ERROR", message_key="errors.internal_error"),
            )
    return await platform_error(
        request,
        PlatformError(503, "SERVICE_UNAVAILABLE", message_key="errors.api_unavailable"),
    )


@app.middleware("http")
async def add_request_id(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = str(uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    if request.url.path.startswith(("/api/v1/auth/", "/api/v1/worlds", "/api/v1/admin/")):
        response.headers["Cache-Control"] = "no-store"
    return response
