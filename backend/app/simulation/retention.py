"""Bound the built-in diagnostic history while preserving its replay fence."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import Connection, RowMapping, text
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.platform.security import row

SERIES = "periodic:300000"
PERIOD_MS = 300_000
VERSION = 1
RETRY_DELAY_SECONDS = 5


class DiagnosticConflict(ValueError):
    """The database cannot prove that the diagnostic sequence is contiguous."""


def checkpoint(conn: Connection, world: UUID) -> RowMapping:
    return (
        conn.execute(
            text(
                "SELECT * FROM simulation.diagnostic_series "
                "WHERE world_id=:world AND version=:version"
            ),
            dict(world=world, version=VERSION),
        )
        .mappings()
        .one()
    )


def block_series(conn: Connection, world: UUID, reason: str) -> None:
    conn.execute(
        text("""UPDATE simulation.diagnostic_series SET blocked_reason=:reason
                WHERE world_id=:world AND version=:version AND blocked_reason IS NULL"""),
        dict(world=world, version=VERSION, reason=reason),
    )


def _history(conn: Connection, world: UUID, after: int, limit: int) -> list[RowMapping]:
    return list(
        conn.execute(
            text("""SELECT t.*, e.simulation_ms AS event_deadline
                    FROM simulation.tasks t LEFT JOIN simulation.events e USING (world_id,task_key)
                    WHERE t.world_id=:world AND t.series_key=:series AND t.due_ms>:after
                    ORDER BY t.due_ms LIMIT :limit"""),
            dict(world=world, series=SERIES, after=after, limit=limit),
        ).mappings()
    )


def _valid_key(task: RowMapping) -> bool:
    return task.task_key in (
        f"periodic:{task.due_ms}",
        f"occurrence:{len(SERIES)}:{SERIES}:{task.due_ms}",
    )


def _backfill(conn: Connection, state: RowMapping, limit: int) -> int:
    history = _history(conn, state.world_id, state.completed_through_ms, limit + 1)
    if not history:
        raise DiagnosticConflict("missing_legacy_successor")
    through = state.completed_through_ms
    marked = []
    ready = False
    for i, task in enumerate(history[:limit]):
        if task.due_ms != through + PERIOD_MS:
            raise DiagnosticConflict("legacy_deadline_gap")
        if task.repeat_ms != PERIOD_MS or not _valid_key(task):
            raise DiagnosticConflict("ambiguous_legacy_identity")
        if task.quarantined_at is not None:
            raise DiagnosticConflict("quarantined_occurrence")
        marked.append(task.task_key)
        if task.completed_at is None:
            if task.event_deadline is not None or i != len(history) - 1:
                raise DiagnosticConflict("ambiguous_legacy_pending")
            ready = True
            break
        if task.event_deadline != task.due_ms:
            raise DiagnosticConflict("ambiguous_legacy_event")
        through = task.due_ms
    if not ready and len(history) <= limit:
        raise DiagnosticConflict("missing_legacy_successor")
    conn.execute(
        text("""UPDATE simulation.tasks SET diagnostic_version=:version
                WHERE world_id=:world AND task_key=ANY(:keys)"""),
        dict(world=state.world_id, version=VERSION, keys=marked),
    )
    conn.execute(
        text("""UPDATE simulation.diagnostic_series SET completed_through_ms=:through, ready=:ready
                WHERE world_id=:world AND version=:version"""),
        dict(world=state.world_id, version=VERSION, through=through, ready=ready),
    )
    return len(marked)


def _prune(
    conn: Connection,
    state: RowMapping,
    through: int,
    excess: int,
    limit: int,
    cutoff: datetime | None = None,
) -> int:
    count = min(limit, (through - state.pruned_through_ms) // PERIOD_MS)
    if cutoff is None:
        count = min(count, excess)
    if count == 0:
        return 0
    history = _history(conn, state.world_id, state.pruned_through_ms, count)
    keys: list[str] = []
    pruned_through = state.pruned_through_ms
    for task in history:
        if (
            task.due_ms != pruned_through + PERIOD_MS
            or task.diagnostic_version != VERSION
            or task.completed_at is None
            or task.quarantined_at is not None
            or task.event_deadline != task.due_ms
            or not _valid_key(task)
        ):
            raise DiagnosticConflict("invalid_completed_prefix")
        if len(keys) >= excess and cutoff is not None and task.completed_at >= cutoff:
            break
        keys.append(task.task_key)
        pruned_through = task.due_ms
    else:
        if len(history) != count:
            raise DiagnosticConflict("missing_completed_prefix")
    if not keys:
        return 0
    deleted = conn.execute(
        text("""DELETE FROM simulation.tasks WHERE world_id=:world AND task_key=ANY(:keys)
                AND diagnostic_version=:version AND completed_at IS NOT NULL
                AND quarantined_at IS NULL"""),
        dict(world=state.world_id, keys=keys, version=VERSION),
    ).rowcount
    if deleted != len(keys):
        raise DiagnosticConflict("changed_completed_prefix")
    conn.execute(
        text("""UPDATE simulation.diagnostic_series SET pruned_through_ms=:through
                WHERE world_id=:world AND version=:version"""),
        dict(world=state.world_id, version=VERSION, through=pruned_through),
    )
    # This latch outlives individual worlds and is set in the deletion transaction.
    conn.execute(
        text("UPDATE simulation.diagnostic_retention_guard SET compacted=true WHERE NOT compacted")
    )
    return deleted


def record_completion(conn: Connection, task: RowMapping, max_pairs: int) -> None:
    state = checkpoint(conn, task.world_id)
    if (
        not state.ready
        or state.blocked_reason is not None
        or task.due_ms != state.completed_through_ms + PERIOD_MS
        or not _valid_key(task)
    ):
        raise DiagnosticConflict("completion_checkpoint_conflict")
    conn.execute(
        text("""UPDATE simulation.diagnostic_series SET completed_through_ms=:due
                WHERE world_id=:world AND version=:version"""),
        dict(due=task.due_ms, world=task.world_id, version=VERSION),
    )
    excess = max(0, (task.due_ms - state.pruned_through_ms) // PERIOD_MS - max_pairs)
    # One-in/one-out at the cap. A lowered cap is caught up in maintenance batches.
    _prune(conn, state, task.due_ms, excess, 1)


@dataclass(frozen=True)
class MaintenanceReservation:
    world_id: UUID
    retry_at: datetime


def _schedule_cleanup(conn: Connection, world: UUID, next_cleanup: datetime) -> None:
    conn.execute(
        text("""UPDATE simulation.diagnostic_series SET next_cleanup_at=:next
                WHERE world_id=:world AND version=:version"""),
        dict(next=next_cleanup, world=world, version=VERSION),
    )


def reserve_maintenance(
    conn: Connection, now: datetime
) -> tuple[MaintenanceReservation | None, bool]:
    """Move one due world to its retry time before attempting any cleanup."""
    oldest = row(
        conn,
        """SELECT world_id FROM simulation.diagnostic_series
           WHERE blocked_reason IS NULL AND next_cleanup_at<=:now
           ORDER BY next_cleanup_at,world_id LIMIT 1""",
        now=now,
    )
    if oldest is None:
        return None, False
    candidate = row(
        conn,
        """SELECT d.world_id FROM worlds.worlds w JOIN simulation.clocks c ON c.world_id=w.id
           JOIN simulation.diagnostic_series d ON d.world_id=w.id
           WHERE d.blocked_reason IS NULL AND d.next_cleanup_at<=:now
           ORDER BY d.next_cleanup_at,d.world_id LIMIT 1 FOR NO KEY UPDATE OF w,c,d SKIP LOCKED""",
        now=now,
    )
    if candidate is None:
        return None, True
    # Another worker could have finished between the candidate read and the claim.
    state = checkpoint(conn, candidate.world_id)
    if state.blocked_reason is not None or state.next_cleanup_at > now:
        return None, True
    retry_at = now + timedelta(seconds=RETRY_DELAY_SECONDS)
    _schedule_cleanup(conn, state.world_id, retry_at)
    return MaintenanceReservation(state.world_id, retry_at), state.world_id != oldest.world_id


def maintain_reserved(
    conn: Connection, settings: Settings, now: datetime, reservation: MaintenanceReservation
) -> dict[str, object]:
    """Apply one bounded batch under the world lock after the reservation commits."""
    result: dict[str, object] = {"world_id": str(reservation.world_id)}
    if now >= reservation.retry_at:
        return {**result, "stale_reservation": True}
    claimed = row(
        conn,
        """SELECT w.id FROM worlds.worlds w JOIN simulation.clocks c ON c.world_id=w.id
           WHERE w.id=:world FOR NO KEY UPDATE OF w,c SKIP LOCKED""",
        world=reservation.world_id,
    )
    if claimed is None:
        return {**result, "skipped_lock": True}
    state = checkpoint(conn, reservation.world_id)
    if state.blocked_reason is not None or state.next_cleanup_at != reservation.retry_at:
        return {**result, "stale_reservation": True}
    limit = settings.sim_diagnostic_maintenance_batch
    try:
        with conn.begin_nested():
            if not state.ready:
                classified = _backfill(conn, state, limit)
                result["classified"] = classified
                delay = 1
            else:
                pending = _history(conn, state.world_id, state.completed_through_ms, 2)
                if len(pending) != 1:
                    raise DiagnosticConflict("missing_or_duplicate_successor")
                successor = pending[0]
                if successor.quarantined_at is not None:
                    raise DiagnosticConflict("quarantined_occurrence")
                if (
                    successor.due_ms != state.completed_through_ms + PERIOD_MS
                    or successor.diagnostic_version != VERSION
                    or successor.completed_at is not None
                    or successor.event_deadline is not None
                    or not _valid_key(successor)
                ):
                    raise DiagnosticConflict("successor_checkpoint_conflict")
                cutoff = now - timedelta(days=settings.sim_diagnostic_retention_days)
                pairs = (state.completed_through_ms - state.pruned_through_ms) // PERIOD_MS
                excess = max(0, pairs - settings.sim_diagnostic_max_pairs)
                removed = _prune(conn, state, state.completed_through_ms, excess, limit, cutoff)
                result["pruned"] = removed
                result["over_cap_pairs"] = max(0, excess - removed)
                remaining = checkpoint(conn, state.world_id)
                oldest_retained = _history(conn, state.world_id, remaining.pruned_through_ms, 1)
                lag = 0.0
                if oldest_retained and oldest_retained[0].completed_at is not None:
                    lag = max(0.0, (cutoff - oldest_retained[0].completed_at).total_seconds())
                result["cleanup_lag_seconds"] = lag
                delay = 1 if excess > removed or lag > 0 else 60
    except DiagnosticConflict as error:
        block_series(conn, state.world_id, str(error))
        result["blocked_reason"] = str(error)
        return result
    except DBAPIError as error:
        sqlstate = getattr(error.orig, "sqlstate", None)
        if error.connection_invalidated or sqlstate not in {"55P03", "57014"}:
            raise
        # The already committed reservation still sets the next eligible time.
        return {
            "world_id": str(state.world_id),
            "retry_sqlstate": sqlstate,
            "retry_at": reservation.retry_at.isoformat(),
        }
    _schedule_cleanup(conn, state.world_id, now + timedelta(seconds=delay))
    return result
