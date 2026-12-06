"""Authorized versioned projections and maintenance controls."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, text

from app.platform.enrollment import manage_world
from app.platform.security import DB, Browser, BrowserWrite, PlatformError, audit, row, unavailable
from app.platform.worlds import player_context
from app.simulation.continuity import boot_id, committed, observe
from app.simulation.engine import mark_runnable_backlog, settle_clock
from app.simulation.technology import elapsed_us, position

router = APIRouter(tags=["simulation"])


class Clock(BaseModel):
    world_id: UUID
    real_time: datetime
    observed_at: datetime
    elapsed_ms: int
    technology_year: int
    technology_release_year: int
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
    technology_year_seconds: (
        Annotated[
            int,
            Field(
                ge=60,
                le=31536000,
                description="Seconds per technology year for future progression.",
            ),
        ]
        | None
    ) = None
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
                  c.technology_remainder_us,c.technology_base_num,c.technology_base_den,
                  c.technology_anchor_us,c.technology_release_floor,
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
    year = result.start_year + int(position(result, elapsed_us(result)))
    floor = result.technology_release_floor
    return Diagnostics.model_validate(
        dict(
            result,
            technology_year=year,
            technology_release_year=year if floor is None else max(year, floor),
        )
    )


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
    reschedule = bool({"paused", "speed", "tick_seconds"} & settings.keys())
    pace_changed = "technology_year_seconds" in settings
    origin_changed = "start_year" in settings
    technology_us = elapsed_us(clock)
    if reschedule or pace_changed or origin_changed:
        reading = observe(conn, boot_id(), publish=False)
        if world.active and not clock.paused:
            technology_us += settle_clock(conn, clock, reading, tick=False)
    if reschedule:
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
    if settings.get("paused") is False:
        mark_runnable_backlog(conn, world_id, operational)
    if pace_changed:
        accrued = position(clock, technology_us)
        conn.execute(
            text("""UPDATE simulation.clocks SET technology_base_num=:numerator,
                        technology_base_den=:denominator, technology_anchor_us=:anchor
                    WHERE world_id=:world"""),
            dict(
                world=world_id,
                numerator=Decimal(accrued.numerator),
                denominator=Decimal(accrued.denominator),
                anchor=Decimal(technology_us),
            ),
        )
        conn.execute(
            text("""INSERT INTO audit.events (action,actor_id,world_id,target_id,
                        previous_technology_year_seconds,new_technology_year_seconds)
                    VALUES ('world.technology_pace_changed',:actor,:world,:world,:old,:new)"""),
            dict(
                actor=actor.account,
                world=world_id,
                old=clock.technology_year_seconds,
                new=settings["technology_year_seconds"],
            ),
        )
    if origin_changed:
        # Keep release eligibility even if an explicit era-origin correction moves the display.
        conn.execute(
            text("""UPDATE simulation.clocks SET technology_release_floor=
                        greatest(technology_release_floor,:reached) WHERE world_id=:world"""),
            dict(world=world_id, reached=clock.start_year + int(position(clock, technology_us))),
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
