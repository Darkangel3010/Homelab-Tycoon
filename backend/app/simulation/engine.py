"""Process one world per transaction with the world row as the serialization lock."""

import logging
from hashlib import sha256
from uuid import UUID

from sqlalchemy import Connection, RowMapping, text
from sqlalchemy.exc import DBAPIError

from app.platform.security import row
from app.simulation.continuity import Reading

logger = logging.getLogger(__name__)
OCCURRENCE_PREFIX = "occurrence:"
MAX_FAILURES = 3


def seed_sample(seed: int, task_key: str) -> int:
    digest = sha256(f"sample-v1:{seed}:{task_key}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % 1_000_000


def enqueue_sample(
    conn: Connection, world: UUID, key: str, due_ms: int, repeat_ms: int | None = None
) -> None:
    """Schedule an initial occurrence with an application-supplied series identity."""
    if key.startswith(OCCURRENCE_PREFIX):
        raise ValueError("Reserved simulation occurrence key")
    conn.execute(
        text("SELECT id FROM worlds.worlds WHERE id=:world FOR NO KEY UPDATE"), dict(world=world)
    )
    _enqueue(conn, world, key, due_ms, repeat_ms, key if repeat_ms is not None else None)
    operational = conn.execute(
        text("SELECT operational_us FROM simulation.continuity")
    ).scalar_one()
    mark_runnable_backlog(conn, world, operational)


def _enqueue(
    conn: Connection, world: UUID, key: str, due_ms: int, repeat_ms: int | None, series: str | None
) -> None:
    values = dict(world=world, key=key, due=due_ms, repeat=repeat_ms, series=series)
    conn.execute(
        text("""INSERT INTO simulation.tasks (world_id,task_key,due_ms,kind,repeat_ms,series_key)
                VALUES (:world,:key,:due,'sample',:repeat,:series) ON CONFLICT DO NOTHING"""),
        values,
    )
    existing = row(
        conn,
        """SELECT 1 FROM simulation.tasks WHERE world_id=:world AND task_key=:key
             AND due_ms=:due AND repeat_ms IS NOT DISTINCT FROM CAST(:repeat AS bigint)
             AND series_key IS NOT DISTINCT FROM CAST(:series AS text)""",
        **values,
    )
    if existing is None:
        raise ValueError("Simulation task key already has a different deadline or recurrence")


def mark_runnable_backlog(conn: Connection, world: UUID, operational: int) -> None:
    conn.execute(
        text("""UPDATE simulation.clocks c
                SET backlog_since_us=greatest(:operational,c.operational_us)
                WHERE c.world_id=:world AND c.backlog_since_us IS NULL AND EXISTS (
                    SELECT 1 FROM simulation.tasks t WHERE t.world_id=c.world_id
                    AND t.completed_at IS NULL AND t.quarantined_at IS NULL
                    AND t.due_ms<=c.elapsed_ms
                    AND t.retry_at_us<=greatest(:operational,c.operational_us)
                )"""),
        dict(world=world, operational=operational),
    )


def settle_clock(conn: Connection, clock: RowMapping, reading: Reading, *, tick: bool) -> int:
    operational = max(clock.operational_us, reading.operational_us)
    credit = operational - clock.operational_us
    elapsed, elapsed_remainder = divmod(clock.elapsed_remainder_us + credit * clock.speed, 1000)
    tech, tech_remainder = divmod(clock.technology_remainder_us + credit, 1000)
    interval_us = clock.tick_seconds * 1_000_000
    next_tick = clock.next_tick_us
    if tick:
        # Keep the cadence, skipping only redundant samples of an already-accounted interval.
        next_tick += (1 + (operational - next_tick) // interval_us) * interval_us
    conn.execute(
        text("""UPDATE simulation.clocks
                SET elapsed_ms=elapsed_ms+:elapsed, elapsed_remainder_us=:elapsed_remainder,
                    technology_ms=technology_ms+:tech, technology_remainder_us=:tech_remainder,
                    tick_count=tick_count+:tick,observed_at=:wall, operational_us=:operational,
                    next_tick_us=:next
                WHERE world_id=:world"""),
        dict(
            elapsed=elapsed,
            elapsed_remainder=elapsed_remainder,
            tech=tech,
            tech_remainder=tech_remainder,
            tick=int(tick and credit > 0),
            wall=reading.wall,
            operational=operational,
            next=next_tick,
            world=clock.world_id,
        ),
    )
    mark_runnable_backlog(conn, clock.world_id, operational)
    return int(credit)


def _complete(conn: Connection, clock: RowMapping, task: RowMapping, reading: Reading) -> None:
    conn.execute(
        text("""INSERT INTO simulation.events
                   (world_id,task_key,simulation_ms,occurred_at,sample)
                VALUES (:world,:key,:due,:now,:sample)"""),
        dict(
            world=clock.world_id,
            key=task.task_key,
            due=task.due_ms,
            now=reading.wall,
            sample=seed_sample(clock.seed, task.task_key),
        ),
    )
    conn.execute(
        text("""UPDATE simulation.tasks SET completed_at=:now
                WHERE world_id=:world AND task_key=:key"""),
        dict(world=clock.world_id, key=task.task_key, now=reading.wall),
    )
    if task.repeat_ms is not None:
        due = task.due_ms + task.repeat_ms
        series = task.series_key
        _enqueue(
            conn,
            clock.world_id,
            f"{OCCURRENCE_PREFIX}{len(series)}:{series}:{due}",
            due,
            task.repeat_ms,
            series,
        )


def _record_failure(
    conn: Connection, world: UUID, task: RowMapping, reading: Reading, error: Exception
) -> None:
    failures = task.failures + 1
    quarantine = failures >= MAX_FAILURES
    conn.execute(
        text("""UPDATE simulation.tasks SET failures=:failures,retry_at_us=:retry,
                    quarantined_at=:quarantined WHERE world_id=:world AND task_key=:key"""),
        dict(
            failures=failures,
            retry=reading.operational_us + (2 ** (failures - 1)) * 1_000_000,
            quarantined=reading.wall if quarantine else None,
            world=world,
            key=task.task_key,
        ),
    )
    logger.warning(
        "simulation.task_failure world_id=%s attempt=%s quarantined=%s error_type=%s",
        world,
        failures,
        quarantine,
        type(error).__name__,
    )


def advance_one(
    conn: Connection, reading: Reading, task_limit: int
) -> tuple[UUID, int, int] | None:
    if not reading.current:
        return None
    operational = reading.operational_us
    candidate = row(
        conn,
        """SELECT c.world_id FROM worlds.worlds w JOIN simulation.clocks c ON c.world_id=w.id
            WHERE w.active AND NOT c.paused AND c.operational_us<=:operational
                AND (c.next_tick_us<=:operational OR EXISTS (
                    SELECT 1 FROM simulation.tasks t WHERE t.world_id=c.world_id
                    AND t.completed_at IS NULL AND t.quarantined_at IS NULL
                    AND t.due_ms<=c.elapsed_ms AND t.retry_at_us<=:operational
                )) ORDER BY c.last_dispatched,c.next_tick_us,c.world_id
            LIMIT 1 FOR NO KEY UPDATE OF w,c SKIP LOCKED""",
        operational=operational,
    )
    if candidate is None:
        return None
    clock = row(
        conn,
        """SELECT c.* FROM simulation.clocks c JOIN worlds.worlds w ON w.id=c.world_id
            WHERE c.world_id=:world AND w.active AND NOT c.paused AND c.operational_us<=:operational
                AND (c.next_tick_us<=:operational OR EXISTS (
                    SELECT 1 FROM simulation.tasks t WHERE t.world_id=c.world_id
                    AND t.completed_at IS NULL AND t.quarantined_at IS NULL
                    AND t.due_ms<=c.elapsed_ms AND t.retry_at_us<=:operational
                ))""",
        world=candidate.world_id,
        operational=operational,
    )
    if clock is None:
        return None
    credit = 0
    if clock.next_tick_us <= operational:
        credit = settle_clock(conn, clock, reading, tick=True)
    processed = 0
    for _ in range(task_limit):
        task = row(
            conn,
            """SELECT t.* FROM simulation.tasks t JOIN simulation.clocks c USING (world_id)
                WHERE t.world_id=:world AND t.completed_at IS NULL AND t.quarantined_at IS NULL
                    AND t.due_ms<=c.elapsed_ms AND t.retry_at_us<=:operational
                ORDER BY due_ms,task_key LIMIT 1""",
            world=clock.world_id,
            operational=operational,
        )
        if task is None:
            break
        try:
            with conn.begin_nested():
                _complete(conn, clock, task, reading)
        except Exception as error:
            if isinstance(error, DBAPIError):
                state = getattr(error.orig, "sqlstate", "") or ""
                if not error.connection_invalidated and state in {"55P03", "57014"}:
                    # The savepoint removed this occurrence's effects. Yield the
                    # claim so the next runnable world gets its turn.
                    break
                if error.connection_invalidated or not state.startswith(("22", "23")):
                    raise
            _record_failure(conn, clock.world_id, task, reading, error)
        else:
            processed += 1
    conn.execute(
        text("""UPDATE simulation.clocks c
                SET last_dispatched=nextval('simulation.dispatch_order'),
                backlog_since_us=CASE WHEN EXISTS (
                    SELECT 1 FROM simulation.tasks t WHERE t.world_id=c.world_id
                    AND t.completed_at IS NULL AND t.quarantined_at IS NULL
                    AND t.due_ms<=c.elapsed_ms AND t.retry_at_us<=:operational
                ) THEN coalesce(c.backlog_since_us,:operational) END
                WHERE c.world_id=:world"""),
        dict(operational=operational, world=clock.world_id),
    )
    return clock.world_id, credit, processed
