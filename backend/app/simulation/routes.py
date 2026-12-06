"""Authorized versioned projections and maintenance controls."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, text

from app.platform.enrollment import manage_world
from app.platform.security import DB, Browser, BrowserWrite, PlatformError, audit, row, unavailable
from app.platform.worlds import player_context
from app.simulation.continuity import boot_id, committed, observe
from app.simulation.engine import settle_clock

router = APIRouter(tags=["simulation"])


class Clock(BaseModel):
    world_id: UUID
    real_time: datetime
    observed_at: datetime
    elapsed_ms: int
    technology_year: int
    technology_ms: int
    speed: int
    tick_count: int
    status: Literal["running", "paused", "delayed", "inactive"]


class Control(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Annotated[int, Field(ge=1)]
    paused: bool | None = None
    speed: Annotated[int, Field(ge=1, le=100)] | None = None
    tick_seconds: Annotated[int, Field(ge=1, le=300)] | None = None
    start_year: Annotated[int, Field(ge=1900, le=2200)] | None = None
    technology_year_seconds: Annotated[int, Field(ge=60, le=31536000)] | None = None
    seed: Annotated[int, Field(ge=0, le=2**63 - 1)] | None = None


class Diagnostics(Clock):
    version: int
    paused: bool
    tick_seconds: int
    next_tick_at: datetime
    next_task_ms: int | None
    quarantined_tasks: int
    start_year: int
    technology_year_seconds: int


class Event(BaseModel):
    id: UUID
    world_id: UUID
    task_key: str
    event_type: Literal["sample.v1"]
    simulation_ms: int
    occurred_at: datetime
    sample: int


@router.get("/admin/worlds/{world_id}/simulation/events")
def recent_events(world_id: UUID, conn: DB, actor: Browser) -> list[Event]:
    manage_world(conn, world_id, actor)
    events = conn.execute(
        text("""SELECT *, 'sample.v1' AS event_type FROM simulation.events WHERE world_id=:world
                ORDER BY occurred_at DESC,simulation_ms DESC,task_key DESC LIMIT 25"""),
        {"world": world_id},
    ).mappings()
    return [Event.model_validate(event) for event in events]


def snapshot(conn: Connection, world: UUID) -> Diagnostics:
    reading = committed(conn, boot_id())
    result = row(
        conn,
        """SELECT c.world_id,c.observed_at,c.elapsed_ms,c.technology_ms,c.speed,c.tick_count,
                  c.paused,c.version,c.tick_seconds,c.start_year,c.technology_year_seconds,
                  CAST(:wall AS timestamptz) AS real_time,
                  CAST(:wall AS timestamptz) +
                    (c.next_tick_us - :operational) * interval '1 microsecond' AS next_tick_at,
                  (SELECT count(*) FROM simulation.tasks t WHERE t.world_id=c.world_id
                      AND t.quarantined_at IS NOT NULL) AS quarantined_tasks,
                  c.start_year + c.technology_ms / (1000::bigint*c.technology_year_seconds)
                     AS technology_year,
                  CASE WHEN NOT w.active THEN 'inactive' WHEN c.paused THEN 'paused'
                       WHEN NOT :current OR :operational > c.next_tick_us
                           + greatest(c.tick_seconds, 15) * 1000000::bigint THEN 'delayed'
                       ELSE 'running' END AS status,
                  (SELECT due_ms FROM simulation.tasks t WHERE t.world_id=c.world_id
                      AND completed_at IS NULL AND quarantined_at IS NULL
                      ORDER BY due_ms,task_key LIMIT 1) AS next_task_ms
           FROM simulation.clocks c JOIN worlds.worlds w ON w.id=c.world_id WHERE w.id=:world""",
        world=world,
        wall=reading.wall,
        operational=reading.operational_us,
        current=reading.current,
    )
    if result is None:
        unavailable()
    return Diagnostics.model_validate(result)


@router.get("/worlds/{world_id}/simulation")
def world_clock(world_id: UUID, conn: DB, actor: Browser) -> Clock:
    player_context(conn, world_id, actor)
    return Clock.model_validate(snapshot(conn, world_id).model_dump())


@router.get("/admin/worlds/{world_id}/simulation")
def diagnostics(world_id: UUID, conn: DB, actor: Browser) -> Diagnostics:
    manage_world(conn, world_id, actor)
    return snapshot(conn, world_id)


@router.patch("/admin/worlds/{world_id}/simulation")
def update_clock(world_id: UUID, changes: Control, conn: DB, actor: BrowserWrite) -> Diagnostics:
    world = manage_world(conn, world_id, actor)
    clock = row(conn, "SELECT * FROM simulation.clocks WHERE world_id=:world", world=world_id)
    if clock is None:
        unavailable()
    if clock.version != changes.version:
        raise PlatformError(409, "VERSION_CONFLICT", message_key="errors.version_conflict")
    settings = {
        field: value
        for field, value in changes.model_dump(exclude={"version"}, exclude_none=True).items()
        if clock[field] != value
    }
    if not settings:
        return snapshot(conn, world_id)
    if {"paused", "speed", "tick_seconds"} & settings.keys():
        reading = observe(conn, boot_id(), publish=False)
        if world.active and not clock.paused:
            settle_clock(conn, clock, reading, tick=False)
        operational = max(clock.operational_us, reading.operational_us)
        conn.execute(
            text("""UPDATE simulation.clocks SET operational_us=:operational,
                        next_tick_us=:next, observed_at=:wall,
                        backlog_since_us=CASE WHEN NOT :pause_changed THEN backlog_since_us END
                    WHERE world_id=:world"""),
            dict(
                operational=operational,
                wall=reading.wall,
                world=world_id,
                pause_changed="paused" in settings,
                next=operational + settings.get("tick_seconds", clock.tick_seconds) * 1_000_000,
            ),
        )
    conn.execute(
        text("""UPDATE simulation.clocks SET paused=coalesce(:paused,paused),
               speed=coalesce(:speed,speed), tick_seconds=coalesce(:tick_seconds,tick_seconds),
               start_year=coalesce(:start_year,start_year),
               technology_year_seconds=coalesce(:technology_year_seconds,technology_year_seconds),
               seed=coalesce(:seed,seed),version=version+1 WHERE world_id=:world"""),
        dict(world=world_id, **changes.model_dump(exclude={"version"})),
    )
    audit(conn, "world.simulation_configured", actor.account, world=world_id, target=world_id)
    return snapshot(conn, world_id)
