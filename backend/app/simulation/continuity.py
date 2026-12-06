"""Publish a shared, monotonic operational clock independently of world processing."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic_ns

from sqlalchemy import Connection, text

SAMPLE_SECONDS = 1
LEASE_US = 15_000_000
# Separate advisory namespace from world locks used by the platform.
# The same kernel boot ID must also share the host monotonic time namespace.
PUBLISHER_LOCK = "hashtextextended(:boot, 84403003)"


@dataclass(frozen=True)
class Reading:
    wall: datetime
    operational_us: int
    current: bool


def boot_id() -> str:
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def observe(
    conn: Connection,
    boot: str,
    *,
    publish: bool,
    monotonic_us: int | None = None,
    reset: bool = False,
    retry_since_us: int | None = None,
) -> Reading:
    # Take the sample after acquiring the lock. A waiting publisher must not move
    # either watermark backward with a timestamp obtained before the prior commit.
    state = conn.execute(text("SELECT * FROM simulation.continuity FOR UPDATE")).mappings().one()
    wall, started = conn.execute(text("SELECT clock_timestamp(), pg_postmaster_start_time()")).one()
    wall = wall.astimezone(UTC)
    mono = monotonic_ns() // 1000 if monotonic_us is None else monotonic_us
    same_boot = state.boot_id == boot
    same_database = state.database_started == started
    registered = state.boot_id is not None
    if registered and (not same_boot or (not publish and monotonic_us is None)):
        # Takeover requires evidence that the old host lost all publisher sessions.
        # Wall-clock jumps cannot cause a healthy host to lose publication authority.
        registered = not bool(
            conn.scalar(
                text("SELECT pg_try_advisory_xact_lock(" + PUBLISHER_LOCK + ")"),
                {"boot": state.boot_id},
            )
        )
    recent = 0 <= mono - state.worker_us < LEASE_US
    # The same registered session can bridge a chain of prompt transaction retries.
    retry_live = retry_since_us is not None and 0 <= mono - retry_since_us < LEASE_US
    live = same_database and registered and (not same_boot or recent or retry_live)
    operational = state.operational_us
    if same_boot and live and not reset:
        operational += max(0, mono - state.monotonic_us)

    if publish and (same_boot or not live):
        conn.execute(
            text("""UPDATE simulation.continuity SET boot_id=:boot, monotonic_us=:mono,
                    worker_us=:mono, wall_at=:wall, operational_us=:operational,
                    database_started=:started"""),
            dict(boot=boot, mono=mono, wall=wall, operational=operational, started=started),
        )
        live = True
    elif not publish and same_boot and live:
        conn.execute(
            text("""UPDATE simulation.continuity SET monotonic_us=:mono,
                    operational_us=:operational"""),
            dict(mono=mono, operational=operational),
        )
    return Reading(wall, operational, live)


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
