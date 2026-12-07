"""World membership, scope authorization, and context-bound API credentials."""

from secrets import token_urlsafe
from typing import Annotated, Literal, NoReturn
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import Connection, RowMapping, text

from app.platform.security import (
    DB,
    Actor,
    Admin,
    AdminWrite,
    Browser,
    BrowserWrite,
    PlatformError,
    Principal,
    audit,
    denied,
    missing,
    row,
    verifier,
)
from app.simulation.continuity import control_boundary
from app.simulation.engine import mark_runnable_backlog, settle_clock

router = APIRouter(tags=["worlds"])


Enrollment = Literal["public", "invitation", "approval", "closed"]


class WorldInput(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    access: Literal["open", "restricted"] = "restricted"
    kind: Literal["main", "private", "development"] = "main"
    enrollment: Enrollment | None = None


class WorldCreate(WorldInput):
    start_year: Annotated[int, Field(ge=1900, le=2200)] = 2000


class WorldUpdate(WorldInput):
    active: bool
    version: Annotated[int, Field(ge=1, le=2147483646)]


class World(WorldInput):
    enrollment: Enrollment
    id: UUID
    active: bool
    version: int


class WorldChoice(World):
    can_enter: bool
    invitation_id: UUID | None
    application_status: Literal["pending", "approved", "rejected"] | None


class Player(BaseModel):
    id: UUID
    world_id: UUID


class Organization(BaseModel):
    id: UUID
    world_id: UUID
    name: str
    role: str


class Grant(BaseModel):
    role: Literal["player", "operator", "administrator"]


class TokenInput(BaseModel):
    organization_id: UUID | None = None
    expires_hours: Annotated[int, Field(ge=1, le=720)] = 24


class TokenInfo(BaseModel):
    id: UUID
    scope: Literal["player:read", "organization:read"]
    organization_id: UUID | None


class IssuedToken(TokenInfo):
    token: str


def check_world_input(body: WorldInput) -> None:
    if (
        not body.name.strip()
        or not body.name.isprintable()
        or (body.kind != "main" and body.access != "restricted")
        or (body.enrollment == "public" and body.access != "open")
    ):
        raise PlatformError(422, "INVALID_INPUT", message_key="errors.invalid_input")


def allowed_world(conn: Connection, world: UUID, actor: Principal) -> RowMapping:
    if actor.world is not None and actor.world != world:
        missing()
    visible = row(
        conn,
        "SELECT id,access,enrollment FROM worlds.worlds WHERE id=:world AND active FOR SHARE",
        world=world,
    )
    if visible is None:
        missing()
    if (
        visible.access == "restricted"
        and row(
            conn,
            "SELECT role FROM worlds.access_grants WHERE world_id=:world AND account_id=:account",
            world=world,
            account=actor.account,
        )
        is None
    ):
        missing()
    return visible


def player_context(conn: Connection, world: UUID, actor: Principal) -> RowMapping:
    allowed_world(conn, world, actor)
    player = row(
        conn,
        "SELECT id,world_id FROM worlds.players WHERE world_id = :world AND account_id = :account",
        world=world,
        account=actor.account,
    )
    if player is None or (actor.player is not None and actor.player != player.id):
        missing()
    return player


def organization_context(
    conn: Connection, world: UUID, organization: UUID, player: UUID
) -> RowMapping:
    membership = row(
        conn,
        """SELECT o.id,o.world_id,o.name,m.role FROM organizations.organizations o
           JOIN organizations.memberships m ON (m.organization_id,m.world_id) = (o.id,o.world_id)
           WHERE o.id = :org AND o.world_id = :world AND m.player_id = :player FOR SHARE OF m""",
        org=organization,
        world=world,
        player=player,
    )
    if membership is None:
        missing()
    return membership


@router.get("/worlds")
def worlds(conn: DB, actor: Browser) -> list[WorldChoice]:
    results = conn.execute(
        text("""SELECT w.*, i.id AS invitation_id, a.status AS application_status,
                  ((p.id IS NOT NULL AND (w.access='open' OR g.account_id IS NOT NULL))
                    OR (w.enrollment <> 'closed' AND (g.account_id IS NOT NULL
                        OR w.enrollment='public'))) AS can_enter
                FROM worlds.worlds w
                LEFT JOIN worlds.players p ON p.world_id=w.id AND p.account_id=:account
                LEFT JOIN worlds.access_grants g ON g.world_id=w.id AND g.account_id=:account
                LEFT JOIN worlds.enrollment_invitations i ON i.world_id=w.id
                  AND i.account_id=:account AND i.revoked_at IS NULL
                  AND i.redeemed_at IS NULL AND i.expires_at > now()
                LEFT JOIN LATERAL (
                  SELECT status FROM worlds.enrollment_applications
                  WHERE world_id=w.id AND account_id=:account ORDER BY created_at DESC,id LIMIT 1
                ) a ON true
                WHERE w.active AND (w.access='open' OR g.account_id IS NOT NULL
                  OR i.id IS NOT NULL OR a.status IS NOT NULL)
                ORDER BY w.name,w.id"""),
        {"account": actor.account},
    )
    return [WorldChoice.model_validate(result) for result in results.mappings()]


def ensure_player(conn: Connection, world: UUID, account: UUID) -> RowMapping:
    player = row(
        conn,
        """INSERT INTO worlds.players (world_id,account_id) VALUES (:world,:account)
           ON CONFLICT (world_id,account_id) DO NOTHING RETURNING id,world_id""",
        world=world,
        account=account,
    )
    if player is not None:
        audit(conn, "world.joined", account, world=world, target=player.id)
        return player
    existing = row(
        conn,
        "SELECT id,world_id FROM worlds.players WHERE world_id=:world AND account_id=:account",
        world=world,
        account=account,
    )
    if existing is None:
        missing()
    return existing


def enrollment_conflict() -> NoReturn:
    raise PlatformError(409, "ENROLLMENT_UNAVAILABLE", message_key="errors.enrollment_unavailable")


@router.post("/worlds/{world_id}/entry")
def enter(world_id: UUID, conn: DB, actor: BrowserWrite) -> Player:
    world = allowed_world(conn, world_id, actor)
    player = row(
        conn,
        "SELECT id,world_id FROM worlds.players WHERE world_id=:world AND account_id=:account",
        world=world_id,
        account=actor.account,
    )
    if player is None:
        if world.enrollment == "closed":
            enrollment_conflict()
        if (
            world.enrollment != "public"
            and row(
                conn,
                "SELECT 1 FROM worlds.access_grants WHERE world_id=:world AND account_id=:account",
                world=world_id,
                account=actor.account,
            )
            is None
        ):
            enrollment_conflict()
        player = ensure_player(conn, world_id, actor.account)
    audit(conn, "world.entered", actor.account, world=world_id, target=player.id)
    return Player.model_validate(player)


@router.get("/worlds/{world_id}/player")
def private_player(world_id: UUID, conn: DB, actor: Actor) -> Player:
    if actor.scope not in {None, "player:read"}:
        denied()
    return Player.model_validate(player_context(conn, world_id, actor))


@router.get("/worlds/{world_id}/organizations/{organization_id}")
def organization(world_id: UUID, organization_id: UUID, conn: DB, actor: Actor) -> Organization:
    if actor.scope is not None and (
        actor.scope != "organization:read" or actor.organization != organization_id
    ):
        denied()
    player = player_context(conn, world_id, actor)
    return Organization.model_validate(
        organization_context(conn, world_id, organization_id, player.id)
    )


@router.post("/worlds/{world_id}/tokens", status_code=201)
def create_token(
    world_id: UUID, body: TokenInput, response: Response, conn: DB, actor: BrowserWrite
) -> IssuedToken:
    # Serialize token issuance with password reset/suspension and revalidate the session.
    row(conn, "SELECT id FROM identity.accounts WHERE id = :id FOR SHARE", id=actor.account)
    if (
        row(
            conn,
            """SELECT id FROM identity.sessions WHERE id = :id AND revoked_at IS NULL
           AND expires_at > now() FOR SHARE""",
            id=actor.credential,
        )
        is None
    ):
        denied()
    player = player_context(conn, world_id, actor)
    scope = "player:read" if body.organization_id is None else "organization:read"
    if body.organization_id is not None:
        membership = organization_context(conn, world_id, body.organization_id, player.id)
        if membership.role not in {"owner", "director", "administrator"}:
            denied()
    token = token_urlsafe(32)
    result = row(
        conn,
        """INSERT INTO identity.api_tokens (verifier, player_id, world_id,
        organization_id, scope, expires_at)
           VALUES (:verifier,:player,:world,:organization,:scope,now() +
           make_interval(hours => :hours))
           RETURNING id, scope, organization_id""",
        verifier=verifier(token),
        player=player.id,
        world=world_id,
        organization=body.organization_id,
        scope=scope,
        hours=body.expires_hours,
    )
    if result is None:
        raise RuntimeError("Expected a row from INSERT RETURNING")
    audit(
        conn,
        "token.created",
        actor.account,
        world=world_id,
        organization=body.organization_id,
        target=result.id,
    )
    response.headers["Cache-Control"] = "no-store"
    return IssuedToken.model_validate(dict(result, token=token))


@router.get("/worlds/{world_id}/tokens")
def tokens(world_id: UUID, conn: DB, actor: Browser) -> list[TokenInfo]:
    player = player_context(conn, world_id, actor)
    results = conn.execute(
        text("""SELECT id,scope,organization_id FROM identity.api_tokens WHERE world_id = :world
                AND player_id = :player AND revoked_at IS NULL AND expires_at > now()
                ORDER BY id"""),
        {"world": world_id, "player": player.id},
    )
    return [TokenInfo.model_validate(result) for result in results.mappings()]


@router.delete("/worlds/{world_id}/tokens/{token_id}", status_code=204)
def revoke_token(world_id: UUID, token_id: UUID, conn: DB, actor: BrowserWrite) -> None:
    player = player_context(conn, world_id, actor)
    result = row(
        conn,
        """UPDATE identity.api_tokens SET revoked_at = now()
           WHERE id = :id AND world_id = :world AND player_id = :player AND revoked_at IS NULL
           RETURNING organization_id""",
        id=token_id,
        world=world_id,
        player=player.id,
    )
    if result is None:
        missing()
    audit(
        conn,
        "token.revoked",
        actor.account,
        world=world_id,
        organization=result.organization_id,
        target=token_id,
    )


@router.get("/admin/worlds")
def all_worlds(conn: DB, _: Admin) -> list[World]:
    return [
        World.model_validate(result)
        for result in conn.execute(text("SELECT * FROM worlds.worlds ORDER BY name,id")).mappings()
    ]


@router.post("/admin/worlds", status_code=201)
def create_world(body: WorldCreate, conn: DB, actor: AdminWrite) -> World:
    check_world_input(body)
    control_boundary(conn)
    result = row(
        conn,
        """INSERT INTO worlds.worlds (name,access,kind,enrollment)
           VALUES (:name,:access,:kind,:enrollment) RETURNING *""",
        **body.model_dump(exclude={"enrollment", "start_year"}),
        enrollment=body.enrollment or ("public" if body.access == "open" else "invitation"),
    )
    if result is None:
        raise RuntimeError("Expected a row from INSERT RETURNING")
    conn.execute(
        text("UPDATE simulation.clocks SET start_year=:start_year WHERE world_id=:world"),
        dict(start_year=body.start_year, world=result.id),
    )
    audit(conn, "world.created", actor.account, world=result.id, target=result.id)
    return World.model_validate(result)


@router.put("/admin/worlds/{world_id}")
def update_world(world_id: UUID, body: WorldUpdate, conn: DB, actor: BrowserWrite) -> World:
    check_world_input(body)
    current = row(conn, "SELECT * FROM worlds.worlds WHERE id = :id FOR UPDATE", id=world_id)
    if current is None:
        missing()
    if actor.role != "administrator":
        grant = row(
            conn,
            "SELECT role FROM worlds.access_grants WHERE world_id = :world AND account_id"
            "= :account",
            world=world_id,
            account=actor.account,
        )
        if grant is None or grant.role != "operator":
            missing()
        if (body.access, body.kind, body.active) != (
            current.access,
            current.kind,
            current.active,
        ) or (body.enrollment is not None and body.enrollment != current.enrollment):
            denied()
    if body.kind != current.kind:
        denied()
    policy = body.enrollment or current.enrollment
    if policy == "public" and body.access == "restricted":
        # A legacy visibility update must not expose a restricted world for public enrollment.
        policy = "invitation"
    if body.version != current.version:
        raise PlatformError(409, "VERSION_CONFLICT", message_key="errors.version_conflict")
    if body.active != current.active:
        reading = control_boundary(conn)
        clock = (
            conn.execute(
                text("SELECT * FROM simulation.clocks WHERE world_id=:world"), dict(world=world_id)
            )
            .mappings()
            .one()
        )
        if current.active and not clock.paused:
            settle_clock(conn, clock, reading, tick=False)
    updated = row(
        conn,
        """UPDATE worlds.worlds SET
        name=:name,access=:access,kind=:kind,active=:active,enrollment=:enrollment,version=version+1
           WHERE id=:id AND version=:version RETURNING *""",
        id=world_id,
        **body.model_dump(exclude={"enrollment"}),
        enrollment=policy,
    )
    if updated is None:
        raise PlatformError(409, "VERSION_CONFLICT", message_key="errors.version_conflict")
    if body.active != current.active:
        baseline = max(clock.operational_us, reading.operational_us)
        conn.execute(
            text("""UPDATE simulation.clocks SET operational_us=:baseline,next_tick_us=:baseline,
                    observed_at=:wall,backlog_since_us=NULL WHERE world_id=:world"""),
            dict(world=world_id, baseline=baseline, wall=reading.wall),
        )
        if body.active:
            mark_runnable_backlog(conn, world_id, reading.operational_us)
    if body.access != current.access or body.active != current.active:
        conn.execute(
            text(
                "UPDATE identity.api_tokens SET revoked_at=now() "
                "WHERE world_id=:world AND revoked_at IS NULL"
            ),
            {"world": world_id},
        )
    if policy != current.enrollment:
        record_policy_change(conn, world_id, actor.account, current.enrollment, policy)
    audit(conn, "world.updated", actor.account, world=world_id, target=world_id)
    return World.model_validate(updated)


def lock_world(conn: Connection, world_id: UUID) -> RowMapping:
    world = row(conn, "SELECT * FROM worlds.worlds WHERE id=:world FOR UPDATE", world=world_id)
    if world is None:
        missing()
    return world


def record_policy_change(
    conn: Connection, world_id: UUID, actor: UUID, before: Enrollment, after: Enrollment
) -> None:
    audit(conn, f"world.policy.{before}.{after}", actor, world=world_id, target=world_id)


@router.put("/admin/worlds/{world_id}/access/{account_id}", status_code=204)
def grant_access(
    world_id: UUID, account_id: UUID, body: Grant, conn: DB, actor: AdminWrite
) -> None:
    lock_world(conn, world_id)
    if row(conn, "SELECT id FROM identity.accounts WHERE id=:id", id=account_id) is None:
        missing()
    conn.execute(
        text("""INSERT INTO worlds.access_grants (world_id,account_id,role) VALUES
        (:world,:account,:role)
                ON CONFLICT (world_id,account_id) DO UPDATE SET role=excluded.role"""),
        {"world": world_id, "account": account_id, "role": body.role},
    )
    audit(conn, "world.access_granted", actor.account, world=world_id, target=account_id)


@router.delete("/admin/worlds/{world_id}/access/{account_id}", status_code=204)
def revoke_access(world_id: UUID, account_id: UUID, conn: DB, actor: AdminWrite) -> None:
    lock_world(conn, world_id)
    removed = row(
        conn,
        """DELETE FROM worlds.access_grants WHERE world_id=:world AND account_id=:account
        RETURNING account_id""",
        world=world_id,
        account=account_id,
    )
    if removed is None:
        missing()
    conn.execute(
        text("""UPDATE identity.api_tokens t SET revoked_at=now() FROM worlds.players p
                WHERE (t.world_id,t.player_id)=(p.world_id,p.id) AND p.world_id=:world
                AND p.account_id=:account AND t.revoked_at IS NULL"""),
        {"world": world_id, "account": account_id},
    )
    invitations = conn.execute(
        text("""UPDATE worlds.enrollment_invitations SET revoked_at=statement_timestamp()
                WHERE world_id=:world AND account_id=:account
                  AND redeemed_at IS NULL AND revoked_at IS NULL RETURNING id"""),
        {"world": world_id, "account": account_id},
    ).scalars()
    for invitation_id in invitations:
        audit(conn, "world.invitation_revoked", actor.account, world=world_id, target=invitation_id)
    applications = conn.execute(
        text("""UPDATE worlds.enrollment_applications SET status='rejected',decided_at=now()
                WHERE world_id=:world AND account_id=:account AND status='pending' RETURNING id"""),
        {"world": world_id, "account": account_id},
    ).scalars()
    for application_id in applications:
        audit(
            conn,
            "world.application_withdrawn",
            actor.account,
            world=world_id,
            target=application_id,
        )
    audit(conn, "world.access_revoked", actor.account, world=world_id, target=account_id)
