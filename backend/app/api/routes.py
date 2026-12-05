from typing import Literal

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.core.health import dependencies_are_ready

router = APIRouter()


class ServiceStatus(BaseModel):
    status: Literal["healthy", "unavailable"]
    api_version: str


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


@router.get("/api/v1/system/status", response_model=ServiceStatus, tags=["platform"])
async def system_status(response: Response) -> ServiceStatus:
    """Minimal API-first endpoint consumed by the initial frontend shell."""
    if not await dependencies_are_ready():
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ServiceStatus(status="unavailable", api_version="v1")
    return ServiceStatus(status="healthy", api_version="v1")

