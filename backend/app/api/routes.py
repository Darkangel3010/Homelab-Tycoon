from typing import Literal

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.health import dependencies_are_ready

router = APIRouter()


class ServiceStatus(BaseModel):
    status: Literal["healthy", "unavailable"]
    api_version: str


class APIError(BaseModel):
    code: str
    message_key: str
    message_params: dict[str, str]
    details: dict[str, str]
    request_id: str


class ErrorEnvelope(BaseModel):
    error: APIError


@router.get("/health/live", response_model=ServiceStatus, tags=["platform"])
async def live() -> ServiceStatus:
    """Process liveness only; dependency checks belong to readiness."""
    return ServiceStatus(status="healthy", api_version="v1")


@router.get("/health/ready", response_model=ServiceStatus, tags=["platform"])
async def ready(response: Response) -> ServiceStatus:
    """Report ready only after authoritative and ephemeral services respond."""
    if not await dependencies_are_ready():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ServiceStatus(status="unavailable", api_version="v1")
    return ServiceStatus(status="healthy", api_version="v1")


@router.get(
    "/api/v1/system/status",
    response_model=ServiceStatus,
    responses={503: {"model": ErrorEnvelope, "description": "Required service unavailable"}},
    tags=["platform"],
)
async def system_status(request: Request) -> ServiceStatus | JSONResponse:
    """Minimal API-first endpoint consumed by the initial frontend shell."""
    if not await dependencies_are_ready():
        problem = ErrorEnvelope(
            error=APIError(
                code="SERVICE_UNAVAILABLE",
                message_key="errors.api_unavailable",
                message_params={},
                details={},
                request_id=request.state.request_id,
            ),
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=problem.model_dump(),
        )
    return ServiceStatus(status="healthy", api_version="v1")
