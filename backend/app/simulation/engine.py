"""Process one world per transaction with the world row as the serialization lock."""

from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID

from sqlalchemy import Connection, text

from app.platform.security import row


def seed_sample(seed: int, task_key: str) -> int:
    digest = sha256(f"sample-v1:{seed}:{task_key}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % 1_000_000


def enqueue_sample(
    conn: Connection, world: UUID, key: str, due_ms: int, repeat_ms: int | None = None
) -> None:
    """Schedule an internal event. Identical retries are safe, conflicting reuse is rejected."""
    values = {"world": world, "key": key, "due": due_ms, "repeat": repeat_ms}
    conn.execute(
        text("""INSERT INTO simulation.tasks (world_id,task_key,due_ms,kind,repeat_ms)
                VALUES (:world,:key,:due,'sample',:repeat) ON CONFLICT DO NOTHING"""),
        values,
    )
    existing = row(
        conn,
        """SELECT 1 FROM simulation.tasks WHERE world_id=:world AND task_key=:key
             AND due_ms=:due AND repeat_ms IS NOT DISTINCT FROM CAST(:repeat AS bigint)""",
        **values,
    )
    if existing is None:
        raise ValueError("Simulation task key already has a different deadline or recurrence")


def advance_one(
    conn: Connection, now: datetime, continuous_since: datetime, task_limit: int
) -> tuple[UUID, int, int] | None:
    candidate = row(
        conn,
        """SELECT c.world_id FROM simulation.clocks c JOIN worlds.worlds w ON w.id=c.world_id
           WHERE w.active AND NOT c.paused AND c.next_tick_at <= :now
           ORDER BY c.next_tick_at,c.world_id LIMIT 1 FOR NO KEY UPDATE OF w SKIP LOCKED""",
        now=now,
    )
    if candidate is None:
        return None
    # A previous holder may have committed between the candidate snapshot and lock.
    clock = row(
        conn,
        """SELECT c.* FROM simulation.clocks c JOIN worlds.worlds w ON w.id=c.world_id
           WHERE c.world_id=:world AND w.active AND NOT c.paused AND c.next_tick_at<=:now""",
        world=candidate.world_id,
        now=now,
    )
    if clock is None:
        return None

    gap_ms = (now - clock.observed_at) // timedelta(milliseconds=1)
    interval_ms = clock.tick_seconds * 1000
    healthy = continuous_since <= clock.observed_at and 0 <= gap_ms <= 2 * interval_ms
    credited = min(gap_ms, interval_ms) if healthy else 0
    elapsed = clock.elapsed_ms + credited * clock.speed
    conn.execute(
        text("""UPDATE simulation.clocks
                SET elapsed_ms=:elapsed,technology_ms=technology_ms+:credited,
                    tick_count=tick_count+:tick,observed_at=:now,next_tick_at=:next
                WHERE world_id=:world"""),
        {
            "elapsed": elapsed,
            "credited": credited,
            "tick": int(credited > 0),
            "now": now,
            "next": now + timedelta(seconds=clock.tick_seconds),
            "world": clock.world_id,
        },
    )
    processed = 0
    for _ in range(task_limit):
        task = row(
            conn,
            """SELECT task_key,due_ms,repeat_ms FROM simulation.tasks
               WHERE world_id=:world AND completed_at IS NULL AND due_ms<=:elapsed
               ORDER BY due_ms,task_key LIMIT 1""",
            world=clock.world_id,
            elapsed=elapsed,
        )
        if task is None:
            break
        conn.execute(
            text("""INSERT INTO simulation.events
                       (world_id,task_key,simulation_ms,occurred_at,sample)
                    VALUES (:world,:key,:due,:now,:sample)"""),
            {
                "world": clock.world_id,
                "key": task.task_key,
                "due": task.due_ms,
                "now": now,
                "sample": seed_sample(clock.seed, task.task_key),
            },
        )
        conn.execute(
            text("""UPDATE simulation.tasks SET completed_at=:now
                    WHERE world_id=:world AND task_key=:key"""),
            {"world": clock.world_id, "key": task.task_key, "now": now},
        )
        if task.repeat_ms is not None:
            due = task.due_ms + task.repeat_ms
            enqueue_sample(conn, clock.world_id, f"periodic:{due}", due, task.repeat_ms)
        processed += 1
    return clock.world_id, credited, processed
