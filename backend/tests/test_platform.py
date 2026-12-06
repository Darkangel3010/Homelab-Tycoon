"""Integration against a dedicated migrated PostgreSQL and Valkey stack."""

import os
from collections.abc import Iterator
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.session import engine
from app.main import app
from app.platform.security import COOKIE, PASSWORDS, row, verifier

pytestmark = pytest.mark.skipif(
    os.environ.get("HT_PLATFORM_INTEGRATION") != "1", reason="requires isolated acceptance stack"
)
HEADERS = {"X-Homelab-Request": "1"}


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as test_client:
        yield test_client


def create_login(client: TestClient, role: str = "player") -> tuple[str, str, str]:
    username = f"test-{uuid4().hex[:16]}"
    email = f"{username}@example.test"
    password = token_urlsafe(24)
    if role == "administrator":
        with engine.begin() as conn:
            conn.execute(
                text("""INSERT INTO identity.accounts (username,email,password_hash,role,approved)
                    VALUES (:username,:email,:password,:role,true)"""),
                dict(username=username, email=email, password=PASSWORDS.hash(password), role=role),
            )
    else:
        code = token_urlsafe(32)
        with engine.begin() as conn:
            conn.execute(
                text("""INSERT INTO identity.challenges VALUES
                    (:verifier,'register',:email,:username,now()+interval '10 minutes')"""),
                dict(verifier=verifier(code), email=email, username=username),
            )
        assert (
            client.post("/auth/verify", json={"code": code, "password": password}).status_code
            == 204
        )
        assert (
            client.post("/auth/verify", json={"code": code, "password": password}).status_code
            == 400
        )
    result = client.post("/auth/login", json={"username": username, "password": password})
    assert result.status_code == 200
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "Secure" in result.headers["set-cookie"]
    assert "SameSite=strict" in result.headers["set-cookie"]
    return username, email, password


def test_login_abuse_validation_revocation_and_expiry(client: TestClient) -> None:
    username, _, password = create_login(client)
    first_cookie = client.cookies[COOKIE]
    result = client.post("/auth/login", json={"username": username, "password": password})
    assert result.status_code == 200
    with TestClient(app, base_url=client.base_url, headers=HEADERS) as attacker:
        attacker.cookies.set(COOKIE, first_cookie)
        assert attacker.get("/auth/me").status_code == 401
    assert client.post("/auth/logout", headers={"X-Homelab-Request": ""}).status_code == 403
    current_cookie = client.cookies[COOKIE]
    assert client.post("/auth/logout").status_code == 204
    client.cookies.set(COOKIE, current_cookie)
    assert client.get("/auth/me").status_code == 401
    client.cookies.clear()
    result = client.post("/auth/login", json={"username": username, "password": password})
    assert result.status_code == 200
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE identity.sessions SET expires_at=now() WHERE verifier=:hash"),
            {"hash": verifier(client.cookies[COOKIE])},
        )
    assert client.get("/auth/me").status_code == 401
    client.cookies.clear()
    invalid = {"username": username, "password": "invalid-input-for-testing"}
    known = client.post("/auth/login", json=invalid)
    unknown = client.post("/auth/login", json={**invalid, "username": f"absent-{uuid4().hex[:12]}"})
    assert known.status_code == unknown.status_code == 401
    assert known.json()["error"]["code"] == unknown.json()["error"]["code"]
    for _ in range(4):
        assert client.post("/auth/login", json=invalid).status_code == 401
    assert client.post("/auth/login", json=invalid).status_code == 429
    result = client.post("/auth/login", json={"username": username, "password": password * 10})
    assert result.status_code == 422
    assert password not in result.text


def test_duplicate_registration_and_password_reset(client: TestClient) -> None:
    username, email, password = create_login(client)
    replacement = token_urlsafe(24)
    for purpose in ("register", "reset"):
        code = token_urlsafe(32)
        with engine.begin() as conn:
            conn.execute(
                text("""INSERT INTO identity.challenges VALUES
                    (:verifier,:purpose,:email,:username,now()+interval '10 minutes')"""),
                dict(verifier=verifier(code), purpose=purpose, email=email, username=username),
            )
        path = "/auth/verify" if purpose == "register" else "/auth/reset/complete"
        assert client.post(path, json={"code": code, "password": replacement}).status_code == 204
        if purpose == "register":
            assert (
                client.post(
                    "/auth/login", json={"username": username, "password": password}
                ).status_code
                == 200
            )
    assert client.get("/auth/me").status_code == 401
    assert (
        client.post("/auth/login", json={"username": username, "password": password}).status_code
        == 401
    )
    assert (
        client.post("/auth/login", json={"username": username, "password": replacement}).status_code
        == 200
    )


def test_world_organization_and_token_boundaries(client: TestClient) -> None:
    create_login(client, "administrator")
    open_result = client.post("/admin/worlds", json={"name": "Acceptance world", "access": "open"})
    assert open_result.status_code == 201
    world = open_result.json()["id"]
    other = client.post("/admin/worlds", json={"name": "Private test", "kind": "private"}).json()[
        "id"
    ]
    with TestClient(app, base_url=client.base_url, headers=HEADERS) as player:
        username, _, _ = create_login(player)
        account = client.get(f"/admin/accounts/{username}").json()["id"]
        assert player.get("/admin/worlds").status_code == 403
        assert player.post("/admin/worlds", json={"name": "Escalation"}).status_code == 403
        assert other not in {item["id"] for item in player.get("/worlds").json()}
        assert player.post(f"/worlds/{other}/entry").status_code == 404
        assert player.get(f"/worlds/{world}/player").status_code == 404
        joining = player.post(f"/worlds/{world}/entry")
        assert joining.status_code == 200
        player_id = joining.json()["id"]
        assert player_id != account
        assert player.post(f"/worlds/{world}/entry").json()["id"] == player_id
        assert (
            client.put(
                f"/admin/worlds/{other}/access/{account}", json={"role": "operator"}
            ).status_code
            == 204
        )
        other_player = player.post(f"/worlds/{other}/entry").json()["id"]
        assert other_player != player_id
        update = dict(
            name="Private renamed", access="restricted", kind="private", active=True, version=1
        )
        assert (
            player.put(
                f"/admin/worlds/{other}", json={**update, "access": "open", "kind": "main"}
            ).status_code
            == 403
        )
        assert player.put(f"/admin/worlds/{other}", json=update).status_code == 200
        assert player.put(f"/admin/worlds/{other}", json=update).status_code == 409

        org = uuid4()
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organizations.organizations VALUES (:org,:world,'Acceptance org')"
                ),
                dict(org=org, world=world),
            )
        context = f"/worlds/{world}/organizations/{org}"
        assert player.get(context).status_code == 404
        with pytest.raises(IntegrityError), engine.begin() as conn:
            conn.execute(
                text("INSERT INTO organizations.memberships VALUES (:world,:org,:player,'owner')"),
                dict(world=world, org=org, player=other_player),
            )
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organizations.memberships VALUES (:world,:org,:player,'read_only')"
                ),
                dict(world=world, org=org, player=player_id),
            )
        token_path = f"/worlds/{world}/tokens"
        assert player.get(context).json()["role"] == "read_only"
        assert player.get(f"/worlds/{other}/organizations/{org}").status_code == 404
        assert player.post(token_path, json={"organization_id": str(org)}).status_code == 403
        with engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE organizations.memberships SET role='owner' WHERE organization_id=:org"
                ),
                {"org": org},
            )
        org_token = player.post(token_path, json={"organization_id": str(org)}).json()
        personal = player.post(token_path, json={}).json()
        auth = {"Authorization": f"Bearer {personal['token']}"}
        org_auth = {"Authorization": f"Bearer {org_token['token']}"}
        assert player.get(f"/worlds/{world}/player", headers=auth).status_code == 200
        assert player.get(f"/worlds/{other}/player", headers=auth).status_code == 404
        assert player.post(token_path, json={}, headers=auth).status_code == 403
        assert player.get(context, headers=auth).status_code == 403
        assert player.get(context, headers=org_auth).status_code == 200
        assert player.get(f"/worlds/{world}/player", headers=org_auth).status_code == 403
        assert personal["token"] not in player.get(token_path).text
        client.post(f"/worlds/{world}/entry")
        assert client.delete(f"{token_path}/{personal['id']}").status_code == 404
        assert player.delete(f"{token_path}/{personal['id']}").status_code == 204
        assert player.get(f"/worlds/{world}/player", headers=auth).status_code == 401
        expiring = player.post(token_path, json={}).json()
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE identity.api_tokens SET expires_at=now() WHERE id=:id"),
                {"id": expiring["id"]},
            )
            conn.execute(
                text("DELETE FROM organizations.memberships WHERE organization_id=:org"),
                {"org": org},
            )
            audit = row(
                conn,
                """SELECT array_agg(action) AS actions FROM audit.events
                                 WHERE world_id=:world AND actor_id=:account""",
                world=world,
                account=account,
            )
        assert audit and {"world.joined", "token.created", "token.revoked"} <= set(audit.actions)
        assert player.get(context, headers=org_auth).status_code == 401
        expired_auth = {"Authorization": f"Bearer {expiring['token']}"}
        assert player.get(f"/worlds/{world}/player", headers=expired_auth).status_code == 401
        assert client.delete(f"/admin/worlds/{other}/access/{account}").status_code == 204
        assert player.get(f"/worlds/{other}/player").status_code == 404


def test_invitation_and_approval_modes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    create_login(client, "administrator")
    password = token_urlsafe(24)
    delivered: list[str] = []
    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_host", "mail")
    monkeypatch.setattr(settings, "smtp_sender", "platform@example.test")
    monkeypatch.setattr(
        "app.platform.identity.send_code", lambda _email, code: delivered.append(code)
    )
    username = f"test-{uuid4().hex[:16]}"
    email = f"{username}@example.test"
    payload = {"username": username, "email": email}

    monkeypatch.setattr(settings, "auth_registration", "invitation")
    uninvited = client.post("/auth/register", json=payload)
    assert uninvited.status_code == 202
    assert delivered == []
    assert client.post("/admin/invitations", json={"email": email}).status_code == 204
    invited = client.post("/auth/register", json=payload)
    assert invited.status_code == uninvited.status_code and invited.text == uninvited.text
    assert (
        client.post(
            "/auth/verify", json={"code": delivered.pop(), "password": password}
        ).status_code
        == 204
    )
    assert client.post("/auth/register", json=payload).status_code == 202
    assert delivered == []

    monkeypatch.setattr(settings, "auth_registration", "approval")
    pending_user = f"test-{uuid4().hex[:16]}"
    pending = {"username": pending_user, "email": f"{pending_user}@example.test"}
    assert client.post("/auth/register", json=pending).status_code == 202
    assert (
        client.post(
            "/auth/verify", json={"code": delivered.pop(), "password": password}
        ).status_code
        == 204
    )
    login = {"username": pending_user, "password": password}
    approval = f"/admin/accounts/{pending_user}/approval"
    with TestClient(app, base_url=client.base_url, headers=HEADERS) as player:
        assert player.post("/auth/login", json=login).status_code == 401
        assert client.put(approval, json={"approved": True}).status_code == 204
        assert player.post("/auth/login", json=login).status_code == 200
        assert player.get("/admin/audit").status_code == 403
        assert player.put(approval, json={"approved": True}).status_code == 403
        session = player.get("/auth/sessions").json()[0]["id"]
        assert client.delete(f"/auth/sessions/{session}").status_code == 404
        assert player.delete(f"/auth/sessions/{session}").status_code == 204
        assert player.get("/auth/me").status_code == 401
        assert player.post("/auth/login", json=login).status_code == 200
        assert client.put(approval, json={"approved": False}).status_code == 204
        assert player.get("/auth/me").status_code == 401
    events = client.get("/admin/audit")
    assert events.status_code == 200
    assert {"account.invited", "account.approved", "account.suspended"} <= {
        event["action"] for event in events.json()
    }
    assert password not in events.text and email not in events.text
