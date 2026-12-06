from fastapi import Response, status
from httpx import ASGITransport, AsyncClient
from pytest import MonkeyPatch, mark

from app.api.routes import live, ready
from app.main import app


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


@mark.asyncio
async def test_status_503_matches_api_error_contract(monkeypatch: MonkeyPatch) -> None:
    async def dependencies_down() -> bool:
        return False

    monkeypatch.setattr("app.api.routes.dependencies_are_ready", dependencies_down)
    path = "/api/v1/system/status"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(path, headers={"X-Request-ID": "client-supplied"})
        schema = (await client.get("/api/v1/openapi.json")).json()

    request_id = response.headers["X-Request-ID"]
    assert request_id and request_id != "client-supplied"
    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "SERVICE_UNAVAILABLE",
            "message_key": "errors.api_unavailable",
            "message_params": {},
            "details": {},
            "request_id": request_id,
        },
    }
    failure = schema["paths"][path]["get"]["responses"]["503"]
    assert failure["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ErrorEnvelope"
    }
    assert set(schema["components"]["schemas"]["APIError"]["required"]) == set(
        response.json()["error"]
    )
