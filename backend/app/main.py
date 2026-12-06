from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes import APIError, ErrorEnvelope, router
from app.db.session import close_database
from app.platform.identity import router as identity
from app.platform.security import PlatformError
from app.platform.worlds import router as worlds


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
        409: "Version conflict",
        422: "Invalid input",
        429: "Rate limit exceeded",
        503: "Service unavailable",
    }.items()
}
app.include_router(identity, prefix="/api/v1", responses=errors)
app.include_router(worlds, prefix="/api/v1", responses=errors)


@app.exception_handler(PlatformError)
async def platform_error(request: Request, exc: PlatformError) -> JSONResponse:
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
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else {}
    return JSONResponse(envelope.model_dump(), status_code=exc.status, headers=headers)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, _: RequestValidationError) -> JSONResponse:
    return await platform_error(
        request,
        PlatformError(
            422,
            "INVALID_INPUT",
            message_key="errors.invalid_input",
        ),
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
