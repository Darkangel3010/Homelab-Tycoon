"""World-scoped enrollment for authenticated platform accounts."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import Connection, RowMapping, text

from app.platform.identity import Username
from app.platform.security import (
    DB,
    Browser,
    BrowserWrite,
    PlatformError,
    Principal,
    audit,
    missing,
    row,
)
from app.platform.worlds import (
    Enrollment,
    Player,
    World,
    enrollment_conflict,
    ensure_player,
    lock_world,
    record_policy_change,
)

router = APIRouter(tags=["world enrollment"])


class PolicyUpdate(BaseModel):
    enrollment: Enrollment
    version: Annotated[int, Field(ge=1, le=2147483646)]


class InvitationRequest(BaseModel):
    username: Username
    expires_hours: Annotated[int, Field(ge=1, le=720)] = 24


class Invitation(BaseModel):
    id: UUID
    username: str
    expires_at: datetime
    status: Literal["pending", "expired", "redeemed", "revoked"]


class Application(BaseModel):
    id: UUID
    username: str
    status: Literal["pending", "approved", "rejected"]


class Decision(BaseModel):
    status: Literal["approved", "rejected"]


class EnrollmentQueue(BaseModel):
    invitations: list[Invitation]
    applications: list[Application]


def manage_world(conn: Connection, world_id: UUID, actor: Principal) -> RowMapping:
    world = lock_world(conn, world_id)
    if (
        actor.role != "administrator"
        and row(
            conn,
            """SELECT 1 FROM worlds.access_grants
           WHERE world_id=:world AND account_id=:account AND role='administrator'""",
            world=world_id,
            account=actor.account,
        )
        is None
    ):
        missing()
    return world


def require_policy(world: RowMapping, policy: Enrollment) -> None:
    if not world.active:
        missing()
    if world.enrollment != policy:
        enrollment_conflict()


def has_world_access(conn: Connection, world: RowMapping, account: UUID) -> bool:
    return (
        row(
            conn,
            """SELECT 1 WHERE EXISTS (SELECT 1 FROM worlds.access_grants
               WHERE world_id=:world AND account_id=:account)
               OR (:listed AND EXISTS (SELECT 1 FROM worlds.players
               WHERE world_id=:world AND account_id=:account))""",
            world=world.id,
            listed=world.access == "open",
            account=account,
        )
        is not None
    )


def admit(conn: Connection, world_id: UUID, account: UUID) -> Player:
    conn.execute(
        text("""INSERT INTO worlds.access_grants (world_id,account_id,role)
                VALUES (:world,:account,'player') ON CONFLICT DO NOTHING"""),
        {"world": world_id, "account": account},
    )
    return Player.model_validate(ensure_player(conn, world_id, account))


@router.get("/worlds/manage")
def manageable_worlds(conn: DB, actor: Browser) -> list[World]:
    data = conn.execute(
        text("""SELECT w.* FROM worlds.worlds w
                WHERE :platform OR EXISTS (SELECT 1 FROM worlds.access_grants g
                    WHERE g.world_id=w.id AND g.account_id=:account AND g.role='administrator')
                ORDER BY w.name,w.id"""),
        {"account": actor.account, "platform": actor.role == "administrator"},
    )
    return [World.model_validate(result) for result in data.mappings()]


@router.put("/worlds/{world_id}/enrollment/policy")
def set_policy(world_id: UUID, body: PolicyUpdate, conn: DB, actor: BrowserWrite) -> World:
    world = manage_world(conn, world_id, actor)
    if body.version != world.version:
        raise PlatformError(409, "VERSION_CONFLICT", message_key="errors.version_conflict")
    if body.enrollment == "public" and world.access != "open":
        enrollment_conflict()
    if body.enrollment == world.enrollment:
        return World.model_validate(world)
    changed = row(
        conn,
        """UPDATE worlds.worlds SET enrollment=:policy,version=version+1
           WHERE id=:world RETURNING *""",
        policy=body.enrollment,
        world=world_id,
    )
    record_policy_change(conn, world_id, actor.account, world.enrollment, body.enrollment)
    return World.model_validate(changed)


@router.get("/worlds/{world_id}/enrollment/queue")
def queue(world_id: UUID, conn: DB, actor: Browser) -> EnrollmentQueue:
    manage_world(conn, world_id, actor)
    invitations = conn.execute(
        text("""SELECT i.id,a.username,i.expires_at,
                  CASE WHEN i.redeemed_at IS NOT NULL THEN 'redeemed'
                       WHEN i.revoked_at < i.expires_at THEN 'revoked'
                       WHEN i.expires_at <= now() THEN 'expired' ELSE 'pending' END AS status
                FROM worlds.enrollment_invitations i JOIN identity.accounts a ON a.id=i.account_id
                WHERE i.world_id=:world
                ORDER BY (i.redeemed_at IS NULL AND i.revoked_at IS NULL
                          AND i.expires_at > now()) DESC,i.created_at DESC,i.id LIMIT 100"""),
        {"world": world_id},
    )
    applications = conn.execute(
        text("""SELECT r.id,a.username,r.status FROM worlds.enrollment_applications r
                JOIN identity.accounts a ON a.id=r.account_id WHERE r.world_id=:world
                ORDER BY (r.status='pending') DESC,r.created_at DESC,r.id LIMIT 100"""),
        {"world": world_id},
    )
    return EnrollmentQueue(
        invitations=[Invitation.model_validate(item) for item in invitations.mappings()],
        applications=[Application.model_validate(item) for item in applications.mappings()],
    )


@router.post("/worlds/{world_id}/enrollment/invitations", status_code=201)
def invite(world_id: UUID, body: InvitationRequest, conn: DB, actor: BrowserWrite) -> Invitation:
    world = manage_world(conn, world_id, actor)
    require_policy(world, "invitation")
    account = row(
        conn,
        "SELECT id,username FROM identity.accounts WHERE username=:username AND approved",
        username=body.username.lower(),
    )
    if account is None:
        missing()
    if has_world_access(conn, world, account.id):
        enrollment_conflict()
    expired = row(
        conn,
        """UPDATE worlds.enrollment_invitations SET revoked_at=now()
           WHERE world_id=:world AND account_id=:account AND redeemed_at IS NULL
             AND revoked_at IS NULL AND expires_at <= now() RETURNING id""",
        world=world_id,
        account=account.id,
    )
    if expired is not None:
        audit(conn, "world.invitation_expired", actor.account, world=world_id, target=expired.id)
    issued = row(
        conn,
        """INSERT INTO worlds.enrollment_invitations (world_id,account_id,expires_at)
           VALUES (:world,:account,now() + make_interval(hours => :hours))
           ON CONFLICT (world_id,account_id) WHERE redeemed_at IS NULL AND revoked_at IS NULL
           DO NOTHING RETURNING id,expires_at""",
        world=world_id,
        account=account.id,
        hours=body.expires_hours,
    )
    if issued is None:
        enrollment_conflict()
    audit(conn, "world.invitation_created", actor.account, world=world_id, target=issued.id)
    return Invitation(
        id=issued.id, username=account.username, expires_at=issued.expires_at, status="pending"
    )


@router.delete("/worlds/{world_id}/enrollment/invitations/{invitation_id}", status_code=204)
def revoke_invitation(world_id: UUID, invitation_id: UUID, conn: DB, actor: BrowserWrite) -> None:
    manage_world(conn, world_id, actor)
    revoked = row(
        conn,
        """UPDATE worlds.enrollment_invitations SET revoked_at=now()
           WHERE id=:id AND world_id=:world AND redeemed_at IS NULL AND revoked_at IS NULL
           RETURNING id""",
        id=invitation_id,
        world=world_id,
    )
    if revoked is None:
        missing()
    audit(conn, "world.invitation_revoked", actor.account, world=world_id, target=revoked.id)


@router.post("/worlds/{world_id}/enrollment/invitations/{invitation_id}/redeem")
def redeem(world_id: UUID, invitation_id: UUID, conn: DB, actor: BrowserWrite) -> Player:
    world = lock_world(conn, world_id)
    # Confirm ownership before returning policy or lifecycle information.
    invitation = row(
        conn,
        """SELECT id,redeemed_at,revoked_at,expires_at <= statement_timestamp() AS expired
           FROM worlds.enrollment_invitations
           WHERE id=:id AND world_id=:world AND account_id=:account""",
        id=invitation_id,
        world=world_id,
        account=actor.account,
    )
    if invitation is None:
        missing()
    require_policy(world, "invitation")
    if invitation.expired or invitation.redeemed_at or invitation.revoked_at:
        enrollment_conflict()
    conn.execute(
        text("UPDATE worlds.enrollment_invitations SET redeemed_at=now() WHERE id=:id"),
        {"id": invitation_id},
    )
    audit(conn, "world.invitation_redeemed", actor.account, world=world_id, target=invitation_id)
    return admit(conn, world_id, actor.account)


@router.post("/worlds/{world_id}/enrollment/applications")
def apply(world_id: UUID, conn: DB, actor: BrowserWrite) -> Application:
    world = lock_world(conn, world_id)
    if (
        world.access == "restricted"
        and world.enrollment != "approval"
        and row(
            conn,
            """SELECT 1 WHERE EXISTS (SELECT 1 FROM worlds.access_grants
               WHERE world_id=:world AND account_id=:account)
           OR EXISTS (SELECT 1 FROM worlds.enrollment_applications
               WHERE world_id=:world AND account_id=:account)""",
            world=world_id,
            account=actor.account,
        )
        is None
    ):
        missing()
    require_policy(world, "approval")
    if has_world_access(conn, world, actor.account):
        enrollment_conflict()
    application = row(
        conn,
        """SELECT id,status FROM worlds.enrollment_applications
           WHERE world_id=:world AND account_id=:account AND status='pending'""",
        world=world_id,
        account=actor.account,
    )
    if application is None:
        application = row(
            conn,
            """INSERT INTO worlds.enrollment_applications (world_id,account_id)
               VALUES (:world,:account) RETURNING id,status""",
            world=world_id,
            account=actor.account,
        )
        if application is None:
            raise RuntimeError("Expected application ID")
        audit(
            conn,
            "world.application_submitted",
            actor.account,
            world=world_id,
            target=application.id,
        )
    account = row(conn, "SELECT username FROM identity.accounts WHERE id=:id", id=actor.account)
    if account is None:
        missing()
    return Application(id=application.id, status=application.status, username=account.username)


@router.put("/worlds/{world_id}/enrollment/applications/{application_id}")
def decide(
    world_id: UUID, application_id: UUID, body: Decision, conn: DB, actor: BrowserWrite
) -> Application:
    world = manage_world(conn, world_id, actor)
    if body.status == "approved":
        require_policy(world, "approval")
    application = row(
        conn,
        """SELECT r.status,r.account_id,a.username,a.approved
           FROM worlds.enrollment_applications r JOIN identity.accounts a ON a.id=r.account_id
           WHERE r.world_id=:world AND r.id=:id FOR SHARE OF a""",
        world=world_id,
        id=application_id,
    )
    if application is None:
        missing()
    if application.status != "pending" or (body.status == "approved" and not application.approved):
        enrollment_conflict()
    conn.execute(
        text("""UPDATE worlds.enrollment_applications SET status=:status,decided_at=now()
                WHERE id=:id AND world_id=:world"""),
        {"status": body.status, "id": application_id, "world": world_id},
    )
    if body.status == "approved":
        admit(conn, world_id, application.account_id)
    audit(
        conn,
        f"world.application_{body.status}",
        actor.account,
        world=world_id,
        target=application_id,
    )
    return Application(id=application_id, status=body.status, username=application.username)
