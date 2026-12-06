"""Integration against a dedicated migrated PostgreSQL and Valkey stack."""

import json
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


def test_recovery_only_issues_for_eligible_accounts(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    _, email, _ = create_login(client)
    sent: list[tuple[str, str]] = []
    settings = get_settings()
    monkeypatch.setattr(settings, "smtp_host", "mail")
    monkeypatch.setattr(settings, "smtp_sender", "platform@example.test")
    monkeypatch.setattr("app.platform.identity.send_code", lambda *args: sent.append(args))
    unknown = f"absent-{uuid4().hex}@example.test"
    known_response = client.post("/auth/reset", json={"email": email})
    unknown_response = client.post("/auth/reset", json={"email": unknown})
    assert (known_response.status_code, known_response.content) == (202, unknown_response.content)
    assert unknown_response.status_code == 202
    assert [address for address, _ in sent] == [email]
    with engine.begin() as conn:
        assert (
            row(
                conn,
                "SELECT email FROM identity.challenges WHERE email=:email",
                email=unknown,
            )
            is None
        )
        assert (
            row(
                conn,
                "SELECT email FROM identity.challenges WHERE verifier=:hash",
                hash=verifier(sent[0][1]),
            )
            is not None
        )


def test_invitation_collision_rollback_concurrent_redemption_and_audit(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from app.core.config import get_settings

    occupied, _, _ = create_login(client, "administrator")
    password = token_urlsafe(24)
    email = f"invited-{uuid4().hex}@example.test"
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_registration", "invitation")
    monkeypatch.setattr(settings, "smtp_host", "mail")
    monkeypatch.setattr(settings, "smtp_sender", "platform@example.test")
    delivered: list[str] = []
    monkeypatch.setattr(
        "app.platform.identity.send_code", lambda _email, code: delivered.append(code)
    )

    registration = {"email": email, "username": occupied}
    concealed = client.post("/auth/register", json=registration)
    assert concealed.status_code == 202 and not delivered
    for _ in range(2):
        assert client.post("/admin/invitations", json={"email": email}).status_code == 204
        assert client.post("/auth/register", json=registration).content == concealed.content
    assert len(delivered) == 2

    collision = client.post("/auth/verify", json={"code": delivered[0], "password": password})
    assert collision.status_code == 409
    assert collision.json()["error"]["code"] == "USERNAME_UNAVAILABLE"
    with engine.begin() as conn:
        active = row(
            conn, "SELECT id,redeemed_at FROM identity.invitations WHERE email=:email", email=email
        )
        assert active is not None and active.redeemed_at is None
        assert (
            row(
                conn,
                "SELECT verifier FROM identity.challenges WHERE verifier=:hash",
                hash=verifier(delivered[0]),
            )
            is not None
        )

    def redeem(code: str) -> int:
        with TestClient(app, base_url=client.base_url, headers=HEADERS) as redeemer:
            return redeemer.post(
                "/auth/verify",
                json={
                    "code": code,
                    "password": password,
                    "username": f"test-{uuid4().hex[:16]}",
                },
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(redeem, delivered)) == [204, 204]
    assert redeem(delivered[0]) == redeem(delivered[1]) == 400
    with engine.begin() as conn:
        redeemed = row(
            conn, "SELECT id,redeemed_at FROM identity.invitations WHERE email=:email", email=email
        )
        assert redeemed is not None and redeemed.id == active.id and redeemed.redeemed_at
        assert (
            conn.execute(
                text("SELECT count(*) FROM identity.accounts WHERE email=:email"), {"email": email}
            ).scalar_one()
            == 1
        )
        actions = (
            conn.execute(
                text("SELECT action FROM audit.events WHERE target_id=:id ORDER BY id"),
                {"id": redeemed.id},
            )
            .scalars()
            .all()
        )
        assert actions == [
            "account.invited",
            "account.invitation_repeated",
            "account.invitation_redeemed",
        ]
    audit_response = client.get("/admin/audit")
    assert email not in audit_response.text and password not in audit_response.text


def test_world_invitation_binding_expiry_revocation_and_concurrency(client: TestClient) -> None:
    from concurrent.futures import ThreadPoolExecutor

    create_login(client, "administrator")
    payload = {"name": "Invited world", "access": "open", "enrollment": "invitation"}
    world = client.post("/admin/worlds", json=payload).json()["id"]
    other = client.post("/admin/worlds", json={**payload, "name": "Other world"}).json()["id"]
    path = f"/worlds/{world}/enrollment"
    foreign = f"/worlds/{other}/enrollment"
    with (
        TestClient(app, base_url=client.base_url, headers=HEADERS) as delegate,
        TestClient(app, base_url=client.base_url, headers=HEADERS) as player,
        TestClient(app, base_url=client.base_url, headers=HEADERS) as outsider,
    ):
        admin_name, _, _ = create_login(delegate)
        username, _, _ = create_login(player)
        create_login(outsider)
        admin_id = client.get(f"/admin/accounts/{admin_name}").json()["id"]
        assert (
            client.put(
                f"/admin/worlds/{world}/access/{admin_id}",
                json={"role": "administrator"},
            ).status_code
            == 204
        )
        assert {item["id"] for item in delegate.get("/worlds/manage").json()} == {world}
        assert delegate.get(f"{foreign}/queue").status_code == 404
        assert (
            delegate.post(f"{foreign}/invitations", json={"username": username}).status_code == 404
        )
        assert player.get(f"{path}/queue").status_code == 404
        assert player.post(f"{path}/invitations", json={"username": username}).status_code == 404
        assert (
            delegate.put(
                f"/admin/worlds/{world}/access/{admin_id}",
                json={"role": "administrator"},
            ).status_code
            == 403
        )
        assert player.post(f"/worlds/{world}/entry").status_code == 409

        def issue() -> str:
            result = delegate.post(f"{path}/invitations", json={"username": username})
            assert result.status_code == 201
            assert set(result.json()) == {"id", "username", "expires_at", "status"}
            return str(result.json()["id"])

        expired = issue()
        with engine.begin() as conn:
            conn.execute(
                text("""UPDATE worlds.enrollment_invitations
                        SET created_at=now()-interval '2 hours', expires_at=now()-interval '1 hour'
                        WHERE id=:id"""),
                {"id": expired},
            )
        assert player.post(f"{path}/invitations/{expired}/redeem").status_code == 409
        revoked = issue()
        assert delegate.delete(f"{path}/invitations/{revoked}").status_code == 204
        assert player.post(f"{path}/invitations/{revoked}/redeem").status_code == 409
        invitation = issue()
        redeem_path = f"{path}/invitations/{invitation}/redeem"
        assert player.post(f"{foreign}/invitations/{invitation}/redeem").status_code == 404
        assert outsider.post(redeem_path).status_code == 404
        assert player.get(f"{path}/queue").status_code == 404
        assert (
            delegate.put(
                f"{path}/policy",
                json={"enrollment": "closed", "version": 1},
            ).status_code
            == 200
        )
        assert player.post(redeem_path).status_code == 409
        assert (
            delegate.put(
                f"{path}/policy",
                json={"enrollment": "invitation", "version": 1},
            ).status_code
            == 409
        )
        assert (
            delegate.put(
                f"{path}/policy",
                json={"enrollment": "invitation", "version": 2},
            ).status_code
            == 200
        )
        player_cookie = player.cookies[COOKIE]

        def redeem(_: int) -> int:
            with TestClient(app, base_url=client.base_url, headers=HEADERS) as contender:
                contender.cookies.set(COOKIE, player_cookie)
                return contender.post(redeem_path).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(redeem, range(2))) == [200, 409]
        established = player.get(f"/worlds/{world}/player").json()["id"]
        assert (
            delegate.put(
                f"{path}/policy",
                json={"enrollment": "closed", "version": 3},
            ).status_code
            == 200
        )
        assert player.post(f"/worlds/{world}/entry").json()["id"] == established
        assert player.post(f"{path}/applications").status_code == 409
        assert outsider.post(f"/worlds/{world}/entry").status_code == 409
        assert delegate.post(f"/worlds/{world}/entry").status_code == 409
        assert delegate.delete(f"{path}/invitations/{invitation}").status_code == 404
        events = [
            event for event in client.get("/admin/audit").json() if event["world_id"] == world
        ]
        assert sum(event["action"] == "world.invitation_redeemed" for event in events) == 1
        assert {
            "world.invitation_created",
            "world.invitation_revoked",
            "world.policy.invitation.closed",
            "world.invitation_redeemed",
        } <= {event["action"] for event in events}
        assert username not in json.dumps(events)


def test_application_decisions_and_platform_closure_are_independent(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from app.core.config import get_settings

    create_login(client, "administrator")
    world = client.post(
        "/admin/worlds",
        json={"name": "Application world", "enrollment": "approval"},
    ).json()["id"]
    path = f"/worlds/{world}/enrollment"
    other = client.post(
        "/admin/worlds",
        json={"name": "Public world", "access": "open"},
    ).json()["id"]
    with TestClient(app, base_url=client.base_url, headers=HEADERS) as player:
        username, _, _ = create_login(player)
        actor_cookie = player.cookies[COOKIE]
        settings = get_settings()
        monkeypatch.setattr(settings, "auth_registration", "closed")
        result = player.post(
            "/auth/register",
            json={
                "username": "closed-registration",
                "email": "closed@example.test",
            },
        )
        assert result.status_code == 202
        assert (
            player.post(
                "/auth/verify",
                json={
                    "code": token_urlsafe(32),
                    "password": token_urlsafe(24),
                },
            ).status_code
            == 403
        )
        assert player.post(f"/worlds/{other}/entry").status_code == 200

        def apply(_: int) -> str:
            with TestClient(app, base_url=client.base_url, headers=HEADERS) as contender:
                contender.cookies.set(COOKIE, actor_cookie)
                result = contender.post(f"{path}/applications")
                assert result.status_code == 200
                return result.json()["id"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, repeated = pool.map(apply, range(2))
        assert first == repeated
        decision = f"{path}/applications/{first}"
        assert player.put(decision, json={"status": "approved"}).status_code == 404
        assert (
            client.put(
                f"/worlds/{other}/enrollment/applications/{first}",
                json={"status": "rejected"},
            ).status_code
            == 404
        )
        assert client.put(decision, json={"status": "rejected"}).json()["status"] == "rejected"
        assert player.post(f"/worlds/{world}/entry").status_code == 404
        latest = apply(0)
        assert latest != first
        assert (
            client.put(
                f"{path}/policy",
                json={"enrollment": "closed", "version": 1},
            ).status_code
            == 200
        )
        assert (
            client.put(
                f"{path}/applications/{latest}",
                json={"status": "approved"},
            ).status_code
            == 409
        )
        assert (
            client.put(
                f"{path}/policy",
                json={"enrollment": "approval", "version": 2},
            ).status_code
            == 200
        )
        assert (
            client.put(
                f"{path}/applications/{latest}",
                json={"status": "approved"},
            ).json()["status"]
            == "approved"
        )
        player_world = player.post(f"/worlds/{world}/entry").json()
        assert player_world["id"] != player.get(f"/worlds/{other}/player").json()["id"]
        assert (
            client.put(
                f"{path}/policy",
                json={"enrollment": "closed", "version": 3},
            ).status_code
            == 200
        )
        assert player.post(f"/worlds/{world}/entry").json() == player_world
        events = [
            event for event in client.get("/admin/audit").json() if event["world_id"] == world
        ]
        actions = [event["action"] for event in events]
        assert actions.count("world.application_submitted") == 2
        assert actions.count("world.application_rejected") == 1
        assert actions.count("world.application_approved") == 1
        assert username not in json.dumps(events)


def test_world_withdrawal_serializes_and_fresh_readmission_reuses_identity(
    client: TestClient,
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    create_login(client, "administrator")
    world = client.post("/admin/worlds", json={"name": "Readmission fixture"}).json()["id"]
    path = f"/worlds/{world}"
    enrollment = f"{path}/enrollment"
    with TestClient(app, base_url=client.base_url, headers=HEADERS) as player:
        username, _, _ = create_login(player)
        account = client.get(f"/admin/accounts/{username}").json()["id"]
        grant = f"/admin/worlds/{world}/access/{account}"
        invitation = client.post(f"{enrollment}/invitations", json={"username": username})
        assert invitation.status_code == 201
        stale = f"{enrollment}/invitations/{invitation.json()['id']}/redeem"
        assert client.put(grant, json={"role": "player"}).status_code == 204
        joined = player.post(f"{path}/entry")
        assert joined.status_code == 200
        identity = joined.json()
        issued = player.post(f"{path}/tokens", json={})
        assert issued.status_code == 201
        token = issued.json()["token"]
        barrier = Barrier(2, timeout=5)

        def redeem() -> int:
            with TestClient(app, base_url=client.base_url, headers=HEADERS) as contender:
                contender.cookies.set(COOKIE, player.cookies[COOKIE])
                barrier.wait()
                return contender.post(stale).status_code

        with ThreadPoolExecutor() as pool:
            redemption = pool.submit(redeem)
            barrier.wait()
            assert client.delete(grant).status_code == 204
            assert redemption.result(timeout=10) in (200, 409)
        assert player.get(f"{path}/player").status_code == 404
        assert player.post(stale).status_code == 409

        fresh = client.post(f"{enrollment}/invitations", json={"username": username})
        assert fresh.status_code == 201
        assert (
            player.post(f"{enrollment}/invitations/{fresh.json()['id']}/redeem").json() == identity
        )
        assert (
            player.get(f"{path}/player", headers={"Authorization": f"Bearer {token}"}).status_code
            == 401
        )
        assert client.delete(grant).status_code == 204
        assert (
            client.put(
                f"{enrollment}/policy", json={"enrollment": "approval", "version": 1}
            ).status_code
            == 200
        )
        request = player.post(f"{enrollment}/applications")
        assert request.status_code == 200
        old_decision = f"{enrollment}/applications/{request.json()['id']}"
        assert client.put(grant, json={"role": "player"}).status_code == 204
        assert client.delete(grant).status_code == 204
        assert client.put(old_decision, json={"status": "approved"}).status_code == 409
        fresh_request = player.post(f"{enrollment}/applications")
        assert fresh_request.status_code == 200
        assert fresh_request.json()["id"] != request.json()["id"]
        decision = f"{enrollment}/applications/{fresh_request.json()['id']}"
        assert client.put(decision, json={"status": "approved"}).status_code == 200
        assert player.get(f"{path}/player").json() == identity
        assert (
            player.get(f"{path}/player", headers={"Authorization": f"Bearer {token}"}).status_code
            == 401
        )
        assert client.delete(grant).status_code == 204
        assert client.put(decision, json={"status": "approved"}).status_code == 409
        assert player.get(f"{path}/player").status_code == 404

        # Deterministically cover withdrawal before redemption, including its audit event.
        assert (
            client.put(
                f"{enrollment}/policy", json={"enrollment": "invitation", "version": 2}
            ).status_code
            == 200
        )
        outstanding = client.post(f"{enrollment}/invitations", json={"username": username})
        assert outstanding.status_code == 201
        invitation_id = outstanding.json()["id"]
        assert client.put(grant, json={"role": "player"}).status_code == 204
        assert client.delete(grant).status_code == 204
        assert player.post(f"{enrollment}/invitations/{invitation_id}/redeem").status_code == 409
        events = client.get("/admin/audit").json()
        assert any(
            e["action"] == "world.invitation_revoked" and e["target_id"] == invitation_id
            for e in events
        )
        assert any(
            e["action"] == "world.application_withdrawn" and e["target_id"] == request.json()["id"]
            for e in events
        )
        assert all(token not in json.dumps(event) for event in events)
