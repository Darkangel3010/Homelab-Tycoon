"""Worker process and Compose health probe."""

import json
import logging
import signal
import sys
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event
from time import monotonic

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import database_is_ready, engine
from app.simulation.engine import advance_one

HEARTBEAT = Path.home() / ".homelab-simulation-heartbeat"
logger = logging.getLogger(__name__)


def run() -> None:
    settings = get_settings()
    continuous_since: datetime | None = None
    last_success: float | None = None
    database_started: datetime | None = None
    HEARTBEAT.unlink(missing_ok=True)
    stopped = Event()
    signal.signal(signal.SIGTERM, lambda *_: stopped.set())
    signal.signal(signal.SIGINT, lambda *_: stopped.set())
    while not stopped.is_set():
        try:
            for _ in range(settings.sim_world_batch):
                if stopped.is_set():
                    break
                with engine.begin() as conn:
                    now: datetime
                    started: datetime
                    now, started = conn.execute(
                        text("SELECT clock_timestamp(), pg_postmaster_start_time()")
                    ).one()
                    if (
                        continuous_since is None
                        or database_started != started
                        or last_success is None
                        or monotonic() - last_success > settings.sim_poll_seconds * 3 + 2
                    ):
                        continuous_since = now
                    database_started = started
                    result = advance_one(conn, now, continuous_since, settings.sim_task_batch)
                last_success = monotonic()
                if result is None:
                    break
                world, credited, events = result
                if events or not credited:
                    logger.info(
                        json.dumps(
                            {
                                "event": "simulation.world_processed",
                                "world_id": str(world),
                                "credited_ms": credited,
                                "events": events,
                            }
                        )
                    )
            HEARTBEAT.touch()
        except SQLAlchemyError as error:
            continuous_since = None
            last_success = None
            HEARTBEAT.unlink(missing_ok=True)
            logger.warning(
                json.dumps(
                    {
                        "event": "simulation.database_unavailable",
                        "error_type": type(error).__name__,
                    }
                )
            )
        stopped.wait(settings.sim_poll_seconds)
    HEARTBEAT.unlink(missing_ok=True)
    engine.dispose()


def healthy() -> bool:
    try:
        age = datetime.now().timestamp() - HEARTBEAT.stat().st_mtime
    except FileNotFoundError:
        return False
    maximum = timedelta(seconds=get_settings().sim_poll_seconds * 3 + 5)
    return 0 <= age < maximum.total_seconds() and database_is_ready()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if sys.argv[1:] == ["--health"]:
        sys.exit(0 if healthy() else 1)
    run()
