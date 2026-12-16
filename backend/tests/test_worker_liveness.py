"""Exercise the real worker loop against PostgreSQL under dispatch contention."""

import os
import signal
import subprocess
import sys
from contextlib import contextmanager
from time import monotonic, sleep

from sqlalchemy import text

from app.core.config import Settings
from app.simulation import worker
from app.simulation.engine import enqueue_sample
from tests.test_simulation import INTEGRATION, world
from tests.test_technology import clock

POLL_SECONDS = 0.1
LIVE_SECONDS = POLL_SECONDS * 3 + 5


def wait_until(condition, timeout=10):
    deadline = monotonic() + timeout
    while not (result := condition()):
        assert monotonic() < deadline, "timed out waiting for the worker"
        sleep(0.05)
    return result


@contextmanager
def worker_process(clock_database, monkeypatch, tmp_path, poll_seconds):
    heartbeat = tmp_path / "heartbeat"
    monkeypatch.setattr(worker, "HEARTBEAT", heartbeat)
    settings = Settings(sim_poll_seconds=poll_seconds)
    monkeypatch.setattr(worker, "get_settings", lambda: settings)

    env = dict(
        os.environ,
        DATABASE_URL=clock_database.url.render_as_string(hide_password=False),
        SIM_POLL_SECONDS=str(poll_seconds),
        SIM_WORLD_BATCH="32",
        SIM_TASK_BATCH="32",
    )
    command = [
        sys.executable,
        "-B",
        "-c",
        "from pathlib import Path; import sys; from app.simulation import worker; "
        "worker.HEARTBEAT = Path(sys.argv[1]); worker.run()",
        str(heartbeat),
    ]
    with subprocess.Popen(command, env=env) as process:  # noqa: S603
        try:
            wait_until(worker.live)
            yield process, heartbeat
        finally:
            if process.poll() is None:
                process.kill()


@INTEGRATION
def test_worker_heartbeat_survives_share_lock_and_expires_when_stalled(
    clock_database, monkeypatch, tmp_path
):
    with clock_database.begin() as conn:
        target = world(conn, tick=1)

    with worker_process(clock_database, monkeypatch, tmp_path, POLL_SECONDS) as (
        process,
        heartbeat,
    ):
        with clock_database.begin() as locker, clock_database.connect() as observer:
            locker.exec_driver_sql("LOCK simulation.events IN SHARE MODE")
            with clock_database.begin() as conn:
                enqueue_sample(conn, target, "liveness-series", 0, 300000)
            # Observe the real event-table lock wait before measuring liveness.
            wait_until(
                lambda: observer.scalar(
                    text("""SELECT EXISTS (
                        SELECT 1 FROM pg_locks WHERE locktype='relation'
                        AND database=(SELECT oid FROM pg_database
                                      WHERE datname=current_database())
                        AND relation='simulation.events'::regclass
                        AND mode='RowExclusiveLock' AND NOT granted
                    )""")
                )
            )
            initial = clock(observer, target).last_dispatched
            expires = monotonic() + LIVE_SECONDS
            # Several two-second statement timeouts fit in one dispatch batch.
            wait_until(
                lambda: monotonic() > expires
                and clock(observer, target).last_dispatched >= initial + 3
            )
            assert worker.live()
            assert observer.execute(
                text("""SELECT failures, completed_at, quarantined_at
                        FROM simulation.tasks WHERE world_id=:world
                        AND task_key='liveness-series'"""),
                dict(world=target),
            ).one() == (0, None, None)
            assert observer.scalar(text("SELECT count(*) FROM simulation.events")) == 0

        with clock_database.connect() as observer:
            wait_until(lambda: observer.scalar(text("SELECT count(*) FROM simulation.events")) == 1)
            tick = clock(observer, target).tick_count
            wait_until(lambda: clock(observer, target).tick_count >= tick + 2)
            assert observer.execute(
                text("SELECT world_id, task_key FROM simulation.events")
            ).one() == (target, "liveness-series")
            assert observer.execute(
                text("""SELECT due_ms, completed_at IS NOT NULL, failures
                        FROM simulation.tasks WHERE world_id=:world
                        AND series_key='liveness-series' ORDER BY due_ms"""),
                dict(world=target),
            ).all() == [(0, True, 0), (300000, False, 0)]

        # Suspend the process, including its publisher, without clearing the
        # heartbeat. An existing process with a stale heartbeat must fail.
        assert worker.live()
        process.send_signal(signal.SIGSTOP)
        wait_until(lambda: not worker.live(), timeout=LIVE_SECONDS + 3)
        assert process.poll() is None
        process.send_signal(signal.SIGCONT)
        wait_until(worker.live)
        process.terminate()
        assert process.wait(timeout=10) == 0
        assert not heartbeat.exists()
        assert not worker.live()


@INTEGRATION
def test_worker_publishes_progress_inside_slow_claim(clock_database, monkeypatch, tmp_path):
    with clock_database.begin() as conn:
        target = world(conn, tick=1)
        conn.execute(
            text("UPDATE simulation.clocks SET paused=true WHERE world_id=:world"),
            dict(world=target),
        )
        for i in range(32):
            enqueue_sample(conn, target, f"slow-{i:02}", 0)
        conn.exec_driver_sql("""
            CREATE FUNCTION simulation.slow_liveness_insert() RETURNS trigger LANGUAGE plpgsql
            AS $$ BEGIN PERFORM pg_sleep(0.35); RETURN NEW; END $$
        """)
        conn.exec_driver_sql("""
            CREATE TRIGGER slow_liveness_insert BEFORE INSERT ON simulation.events
            FOR EACH ROW EXECUTE FUNCTION simulation.slow_liveness_insert()
        """)

    # At the default 1s polling interval, a claim with 32 slow inserts
    # spans the eight-second heartbeat window without committing partial work.
    with worker_process(clock_database, monkeypatch, tmp_path, 1) as (process, heartbeat):
        with clock_database.begin() as conn:
            conn.execute(
                text("UPDATE simulation.clocks SET paused=false WHERE world_id=:world"),
                dict(world=target),
            )
        with clock_database.connect().execution_options(isolation_level="AUTOCOMMIT") as observer:
            inserts = text("""SELECT xact_start,query_start FROM pg_stat_activity
                WHERE datname=current_database() AND state='active'
                AND query LIKE 'INSERT INTO simulation.events%'""")
            event_count = text("SELECT count(*) FROM simulation.events WHERE world_id=:world")
            params = dict(world=target)
            first_insert = wait_until(lambda: observer.execute(inserts).first())
            first_heartbeat = heartbeat.read_text()
            deadline = monotonic() + 8
            while monotonic() < deadline:
                assert process.poll() is None
                assert observer.scalar(event_count, params) == 0
                sleep(0.05)
            later_insert = wait_until(lambda: observer.execute(inserts).first(), timeout=2)
            assert later_insert.xact_start == first_insert.xact_start
            assert later_insert.query_start > first_insert.query_start
            assert worker.live()
            assert heartbeat.read_text() != first_heartbeat
            assert observer.scalar(event_count, params) == 0

            # A stopped process inside the same transaction must still expire.
            process.send_signal(signal.SIGSTOP)
            wait_until(lambda: not worker.live(), timeout=11)
            assert process.poll() is None
            assert observer.scalar(event_count, params) == 0
            process.send_signal(signal.SIGCONT)

            wait_until(lambda: observer.scalar(event_count, params) == 32)
            tick = clock(observer, target).tick_count
            wait_until(lambda: clock(observer, target).tick_count >= tick + 2)
            assert observer.execute(
                text("""SELECT count(*), count(DISTINCT task_key) FROM simulation.events
                        WHERE world_id=:world"""),
                params,
            ).one() == (32, 32)
            assert (
                observer.scalar(
                    text("""SELECT count(*) FROM simulation.tasks WHERE world_id=:world
                        AND completed_at IS NOT NULL AND failures=0"""),
                    params,
                )
                == 32
            )
        process.terminate()
        assert process.wait(timeout=10) == 0
