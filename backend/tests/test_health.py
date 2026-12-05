from fastapi import Response, status
from pytest import MonkeyPatch, mark

from app.api.routes import live, ready


@mark.asyncio
async def test_liveness_is_available_without_dependencies() -> None:
    response = await live()

    assert response.status == "healthy"
    assert response.api_version == "v1"


@mark.asyncio
async def test_readiness_returns_service_unavailable_when_dependencies_are_down(
    monkeypatch: MonkeyPatch,
) -> None:
    async def dependencies_down() -> bool:
        return False

    monkeypatch.setattr("app.api.routes.dependencies_are_ready", dependencies_down)
    http_response = Response()

    response = await ready(http_response)

    assert http_response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.status == "unavailable"
