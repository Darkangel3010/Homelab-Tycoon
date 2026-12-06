import pytest
from httpx import ASGITransport, AsyncClient
from starlette.types import Message, Receive, Scope, Send
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.main import app


@pytest.mark.asyncio
async def test_platform_openapi_distinguishes_credentials_and_csrf() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        paths = (await client.get("/api/v1/openapi.json")).json()["paths"]
        login = paths["/api/v1/auth/login"]["post"]
        logout = paths["/api/v1/auth/logout"]["post"]
        player = paths["/api/v1/worlds/{world_id}/player"]["get"]
        invite = paths["/api/v1/admin/invitations"]["post"]
        assert login["responses"]["405"]["headers"]["Allow"]["schema"]["type"] == "string"
        enrollment = paths["/api/v1/worlds/{world_id}/enrollment/policy"]["put"]
        redemption = paths[
            "/api/v1/worlds/{world_id}/enrollment/invitations/{invitation_id}/redeem"
        ]["post"]
        assert enrollment["security"] == redemption["security"] == [{"APIKeyCookie": []}]
        assert any(
            p["name"] == "X-Homelab-Request" and p["required"] for p in redemption["parameters"]
        )
        assert "security" not in login
        assert logout["security"] == invite["security"] == [{"APIKeyCookie": []}]
        assert player["security"] == [{"APIKeyCookie": []}, {"HTTPBearer": []}]
        assert all(item["name"] != "X-Homelab-Request" for item in player.get("parameters", []))
        for operation in (login, logout, invite):
            header = next(p for p in operation["parameters"] if p["in"] == "header")
            assert header["name"] == "X-Homelab-Request"
            assert header["required"] and header["schema"]["const"] == "1"
            assert operation["responses"]["503"]["content"]["application/json"]["schema"] == {
                "$ref": "#/components/schemas/ErrorEnvelope"
            }


@pytest.mark.asyncio
async def test_versioned_router_errors_preserve_allow_header() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        missing = await client.get("/api/v1/missing")
        wrong_method = await client.get("/api/v1/auth/login")
        assert missing.status_code == 404
        assert wrong_method.status_code == 405
        assert wrong_method.headers["allow"] == "POST"
        multi_method = await client.options("/api/v1/admin/worlds")
        assert set(multi_method.headers["allow"].split(", ")) == {"GET", "POST"}
        for response, code in (
            (missing, "NOT_FOUND"),
            (wrong_method, "METHOD_NOT_ALLOWED"),
            (multi_method, "METHOD_NOT_ALLOWED"),
        ):
            error = response.json()["error"]
            assert error["code"] == code
            assert error["request_id"] == response.headers["x-request-id"]
            assert error["details"] == {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("peer", "forwarded", "expected"),
    [
        ("172.31.246.2", "192.0.2.1", "192.0.2.1"),
        ("172.31.246.2", "192.0.2.2", "192.0.2.2"),
        ("127.0.0.1", "192.0.2.1", "127.0.0.1"),
        ("172.31.246.3", "192.0.2.2", "172.31.246.3"),
    ],
)
async def test_only_exact_nginx_peer_can_forward_client_address(
    peer: str,
    forwarded: str,
    expected: str,
) -> None:
    async def probe(scope: Scope, _: Receive, __: Send) -> None:
        assert scope["client"][0] == expected

    async def receive() -> Message:
        raise AssertionError("The scope probe does not consume HTTP messages")

    async def send(_: Message) -> None:
        raise AssertionError("The scope probe does not send an HTTP response")

    proxy = ProxyHeadersMiddleware(probe, trusted_hosts="172.31.246.2")
    await proxy(
        {
            "type": "http",
            "client": (peer, 5555),
            "headers": [
                (b"x-forwarded-for", forwarded.encode()),
            ],
        },
        receive,
        send,
    )
