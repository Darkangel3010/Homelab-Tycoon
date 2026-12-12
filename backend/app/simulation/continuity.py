"""Accumulate the union of operating intervals witnessed by PostgreSQL sessions."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic_ns, sleep

from psycopg.types.multirange import Multirange
from psycopg.types.range import Range
from sqlalchemy import Connection, RowMapping, text

from app.platform.security import unavailable

SAMPLE_SECONDS = 1
LEASE_US = 15_000_000


@dataclass(frozen=True)
class Reading:
    wall: datetime
    operational_us: int
    current: bool


def boot_id() -> str:
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def monotonic_us() -> int:
    return monotonic_ns() // 1000


def _lock_clock(conn: Connection) -> RowMapping:
    return conn.execute(text("SELECT * FROM simulation.continuity FOR UPDATE")).mappings().one()


@dataclass(frozen=True)
class Evidence:
    live: list[int]
    earliest_live: int | None
    latest_live: int | None
    latest: int
    acknowledged: int
    coverage: Multirange[int]


def _evidence(conn: Connection, cursor: int) -> Evidence:
    # Membership can only grow under the clock lock. Check for disconnects BEFORE
    # reading the journal so a departed session's final commit is always included.
    live = list(
        conn.execute(
            text("""
        SELECT p.id FROM simulation.publishers p JOIN pg_locks l
          ON l.locktype='advisory' AND l.classid=84403003 AND l.objid=p.id::oid
          AND l.objsubid=2 AND l.mode='ShareLock' AND l.granted
          AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
    """)
        ).scalars()
    )
    row = conn.execute(
        text("""
        SELECT min(sampled_us) FILTER (WHERE id=ANY(:live)),
               max(sampled_us) FILTER (WHERE id=ANY(:live)),
               coalesce(max(sampled_us),:cursor),
               coalesce(max(observation_request) FILTER (WHERE id=ANY(:live)),0),
               coalesce(range_agg(coverage), '{}'::int8multirange)
        FROM simulation.publishers
    """),
        dict(live=live, cursor=cursor),
    ).one()
    return Evidence(live, *row)


def _settle(
    conn: Connection, state: RowMapping, evidence: Evidence, through: int | None = None
) -> Reading:
    # A lagging live session may still fill a hole. Finalize holes only through
    # the oldest live observation. Fully covered intervals can advance immediately.
    cursor = state.monotonic_us
    frontier = max(cursor, evidence.earliest_live if evidence.live else evidence.latest)
    intervals = [(r.lower, r.upper) for r in evidence.coverage]
    if through is not None and evidence.latest_live is not None:
        intervals.append((evidence.latest_live, through))
    operational = state.operational_us
    for start, end in sorted(intervals):
        if start > frontier:
            break
        operational += max(0, end - max(start, cursor))
        cursor = max(cursor, end)
        frontier = max(frontier, end)
    wall = conn.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)
    conn.execute(
        text("""
        UPDATE simulation.continuity SET operational_us=:op,monotonic_us=:frontier,
            worker_us=:frontier,
            wall_at=CASE WHEN monotonic_us<:frontier THEN :wall ELSE wall_at END
    """),
        dict(op=operational, frontier=frontier, wall=wall),
    )
    conn.execute(
        text("""
        DELETE FROM simulation.publishers WHERE NOT (id=ANY(:live)) AND sampled_us<=:frontier
    """),
        dict(live=evidence.live, frontier=frontier),
    )
    return Reading(
        wall, operational, frontier == through if through is not None else bool(evidence.live)
    )


@dataclass
class Publisher:
    id: int
    last_us: int
    pending: list[tuple[int, int]]

    def record(self, conn: Connection) -> None:
        # Read the request before sampling. The acknowledgement and this exact
        # sample become visible in the same journal commit, including on retry.
        with conn.begin():
            request = conn.execute(
                text(
                    "SELECT CASE WHEN is_called THEN last_value ELSE 0 END "
                    "FROM simulation.observation_requests"
                )
            ).scalar_one()
            now = monotonic_us()
            if 0 < now - self.last_us < LEASE_US:
                if self.pending and self.pending[-1][1] == self.last_us:
                    self.pending[-1] = self.pending[-1][0], now
                else:
                    self.pending.append((self.last_us, now))
            self.last_us = now
            ranges = Multirange([Range(a, b) for a, b in self.pending])
            conn.execute(
                text("""
                UPDATE simulation.publishers SET sampled_us=:now, observation_request=:request,
                    coverage=(coverage + CAST(:ranges AS int8multirange)) *
                    int8multirange(int8range(
                        (SELECT monotonic_us FROM simulation.continuity), NULL))
                WHERE id=:id
            """),
                dict(id=self.id, now=now, ranges=ranges, request=request),
            )
        self.pending.clear()


def register(conn: Connection, boot: str) -> Publisher | None:
    state = _lock_clock(conn)
    arrival = monotonic_us()
    evidence = _evidence(conn, state.monotonic_us)
    if evidence.live and state.boot_id != boot:
        return None
    _settle(conn, state, evidence)
    now = max(arrival, evidence.latest_live or arrival)
    if not evidence.live:
        # The old cohort is fully drained. The new cohort starts at zero
        # duration even on the same host and after a PostgreSQL restart.
        conn.execute(
            text("""
            UPDATE simulation.continuity SET boot_id=:boot,
                database_started=pg_postmaster_start_time(),
                monotonic_us=:now,worker_us=:now,wall_at=clock_timestamp()
        """),
            dict(boot=boot, now=now),
        )
    previous = evidence.latest_live
    start = previous if previous is not None and 0 <= now - previous < LEASE_US else now
    identity = conn.execute(
        text("""
        INSERT INTO simulation.publishers(sampled_us,coverage)
        VALUES (:now,int8multirange(int8range(:start,:now))) RETURNING id
    """),
        dict(now=now, start=start),
    ).scalar_one()
    conn.execute(text("SELECT pg_advisory_lock_shared(84403003,:id)"), dict(id=identity))
    return Publisher(identity, now, [])


def publish(conn: Connection) -> Reading:
    state = _lock_clock(conn)
    return _settle(conn, state, _evidence(conn, state.monotonic_us))


def control_boundary(conn: Connection) -> Reading:
    state = _lock_clock(conn)
    # A session observed live below covered this instant. Registration cannot
    # begin while we hold the projection lock.
    arrival = monotonic_us()
    evidence = _evidence(conn, state.monotonic_us)
    local_boot = boot_id()
    if not evidence.live:
        if state.boot_id is not None and state.boot_id != local_boot:
            unavailable()
        return _settle(conn, state, evidence)
    if state.boot_id == local_boot:
        now = max(arrival, evidence.latest)
        if evidence.latest_live is None or not 0 <= now - evidence.latest_live < LEASE_US:
            unavailable()
        result = _settle(conn, state, evidence, now)
    else:
        # nextval is immediately visible to publishers while this transaction
        # holds the projection lock. Each control, including a retry, has a
        # distinct ticket. A sample already in flight cannot acknowledge it.
        request = conn.execute(
            text("SELECT nextval('simulation.observation_requests')")
        ).scalar_one()
        while evidence.acknowledged != request:
            if monotonic_us() - arrival >= 4 * SAMPLE_SECONDS * 1_000_000:
                unavailable()
            sleep(0.05)
            evidence = _evidence(conn, state.monotonic_us)
            if not evidence.live:
                unavailable()
        # All live samples belong to the same source boot. The newest is at
        # least as recent as the sample that acknowledged this request.
        result = _settle(conn, state, evidence, evidence.latest_live)
    if not result.current:
        unavailable()
    return result


def committed(conn: Connection, boot: str) -> Reading:
    state = (
        conn.execute(
            text("""SELECT *, clock_timestamp() AS wall,
                        pg_postmaster_start_time() AS started FROM simulation.continuity""")
        )
        .mappings()
        .one()
    )
    wall = state.wall.astimezone(UTC)
    age = (
        monotonic_ns() // 1000 - state.worker_us
        if state.boot_id == boot
        else (wall - state.wall_at.astimezone(UTC)) // timedelta(microseconds=1)
    )
    live = (
        state.boot_id is not None
        and state.database_started == state.started
        and 0 <= age < LEASE_US
    )
    return Reading(wall, state.operational_us, live)
