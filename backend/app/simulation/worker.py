"""Publish continuity, process runnable worlds and report independent health signals."""

import json
import logging
import signal
import sys
from pathlib import Path
from threading import Event, Thread
from time import monotonic_ns

from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from app.core.config import get_settings
from app.db.session import engine, retryable_transaction
from app.simulation.continuity import (
    SAMPLE_SECONDS,
    Reading,
    boot_id,
    committed,
    publish,
    register,
)
from app.simulation.engine import advance_one

HEARTBEAT = Path.home() / ".homelab-simulation-heartbeat"
logger = logging.getLogger(__name__)


def publish_until_stop(stopped: Event, boot: str) -> None:
    while not stopped.is_set():
        try:
            with engine.connect() as conn:
                # The advisory registration ends with this physical session.
                conn.detach()
                with conn.begin():
                    publisher = register(conn, boot)
                if publisher is None:
                    stopped.wait(SAMPLE_SECONDS)
                    continue
                while not stopped.wait(SAMPLE_SECONDS):
                    try:
                        publisher.record(conn)
                        with conn.begin():
                            publish(conn)
                    except DBAPIError as error:
                        if error.connection_invalidated or not retryable_transaction(error):
                            raise
                        logger.warning(
                            "simulation.publisher_retry sqlstate=%s",
                            getattr(error.orig, "sqlstate", None),
                        )
        except SQLAlchemyError as error:
            logger.warning("simulation.publisher_unavailable error_type=%s", type(error).__name__)
            stopped.wait(SAMPLE_SECONDS)


def run() -> None:
    settings = get_settings()
    host_boot = boot_id()
    HEARTBEAT.unlink(missing_ok=True)
    next_heartbeat = HEARTBEAT.with_suffix(".tmp")
    stopped = Event()
    signal.signal(signal.SIGTERM, lambda *_: stopped.set())
    signal.signal(signal.SIGINT, lambda *_: stopped.set())
    publisher = Thread(target=publish_until_stop, args=(stopped, host_boot))
    publisher.start()
    try:
        while not stopped.is_set():
            try:
                for _ in range(settings.sim_world_batch):
                    if stopped.is_set():
                        break
                    with engine.begin() as conn:
                        result = advance_one(
                            conn, committed(conn, host_boot), settings.sim_task_batch
                        )
                    # Publish after the transaction ends, even if contention
                    # yielded the claim. Readers always see a complete value.
                    next_heartbeat.write_text(str(monotonic_ns()))
                    next_heartbeat.replace(HEARTBEAT)
                    if result is None:
                        break
                    world, credited, events = result
                    if events:
                        logger.info(
                            json.dumps(
                                {
                                    "event": "simulation.world_processed",
                                    "world_id": str(world),
                                    "credited_us": credited,
                                    "events": events,
                                }
                            )
                        )
            except SQLAlchemyError as error:
                logger.warning(
                    "simulation.processing_unavailable error_type=%s", type(error).__name__
                )
            stopped.wait(settings.sim_poll_seconds)
    finally:
        stopped.set()
        publisher.join()
        HEARTBEAT.unlink(missing_ok=True)
        next_heartbeat.unlink(missing_ok=True)
        engine.dispose()


def progress_healthy(conn: Connection, reading: Reading, grace_us: int) -> bool:
    # Paused and inactive worlds, and an empty deployment, carry no progress obligation.
    return not bool(
        conn.scalar(
            text("""
        SELECT EXISTS (
            SELECT 1 FROM simulation.clocks c JOIN worlds.worlds w ON w.id=c.world_id
            WHERE w.active AND NOT c.paused AND (
                NOT :current OR c.next_tick_us<:cutoff OR EXISTS (
                    SELECT 1 FROM simulation.tasks t WHERE t.world_id=c.world_id
                        AND t.completed_at IS NULL AND (t.quarantined_at IS NOT NULL OR
                            (t.due_ms<=c.elapsed_ms AND greatest(t.retry_at_us,
                                coalesce(c.backlog_since_us,
                                    CASE WHEN t.failures=0 THEN c.operational_us END))<:cutoff))
                )
            )
        )
    """),
            dict(current=reading.current, cutoff=reading.operational_us - grace_us),
        )
    )


def live() -> bool:
    try:
        age = monotonic_ns() - int(HEARTBEAT.read_text())
    except (OSError, ValueError):
        return False
    return 0 <= age < (get_settings().sim_poll_seconds * 3 + 5) * 1_000_000_000


def healthy() -> bool:
    if not live():
        return False
    try:
        with engine.connect() as conn:
            grace_us = int(max(15, get_settings().sim_poll_seconds * 3 + 5) * 1_000_000)
            return progress_healthy(conn, committed(conn, boot_id()), grace_us)
    except SQLAlchemyError:
        return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if sys.argv[1:] == ["--drain"]:
        with engine.begin() as conn:
            publish(conn)
            remaining = conn.scalar(text("SELECT count(*) FROM simulation.publishers"))
        if remaining:
            logger.error("simulation.publishers_still_registered")
        sys.exit(1 if remaining else 0)
    if sys.argv[1:] == ["--health"]:
        sys.exit(0 if healthy() else 1)
    if sys.argv[1:] == ["--live"]:
        sys.exit(0 if live() else 1)
    run()
