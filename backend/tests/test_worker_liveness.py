"""Exercise the real worker loop against PostgreSQL under dispatch contention."""

import os
import signal
import subprocess
import sys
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
    while not condition():
        assert monotonic() < deadline, "timed out waiting for the worker"
        sleep(0.05)


@INTEGRATION
def test_worker_heartbeat_survives_share_lock_and_expires_when_stalled(
    clock_database, monkeypatch, tmp_path
):
    heartbeat = tmp_path / "heartbeat"
    monkeypatch.setattr(worker, "HEARTBEAT", heartbeat)
    settings = Settings(sim_poll_seconds=POLL_SECONDS)
    monkeypatch.setattr(worker, "get_settings", lambda: settings)

    with clock_database.begin() as conn:
        target = world(conn, tick=1)

    env = dict(
        os.environ,
        DATABASE_URL=clock_database.url.render_as_string(hide_password=False),
        SIM_POLL_SECONDS=str(POLL_SECONDS),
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
                wait_until(
                    lambda: observer.scalar(text("SELECT count(*) FROM simulation.events")) == 1
                )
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
        finally:
            if process.poll() is None:
                process.kill()
