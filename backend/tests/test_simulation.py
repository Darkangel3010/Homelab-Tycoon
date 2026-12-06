from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from os import environ
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.db.session import engine
from app.main import app
from app.simulation.continuity import Reading, observe
from app.simulation.engine import advance_one, enqueue_sample, seed_sample
from app.simulation.worker import progress_healthy
from tests.test_platform import HEADERS, create_login

BASE = datetime(2001, 1, 1, tzinfo=UTC)
INTEGRATION = pytest.mark.skipif(
    environ.get("HT_PLATFORM_INTEGRATION") != "1", reason="requires PostgreSQL and Valkey"
)


def test_seeded_events_are_stable() -> None:
    assert seed_sample(19, "example") == seed_sample(19, "example")
    assert seed_sample(19, "example") != seed_sample(20, "example")
    assert seed_sample(19, "example") != seed_sample(19, "other")


def reading(seconds: float, wall: datetime = BASE) -> Reading:
    return Reading(wall, round(seconds * 1_000_000), True)


def world(conn: Connection, speed: int = 1, start: int = 0, tick: int = 5):
    identity = conn.scalar(
        text("""INSERT INTO worlds.worlds (name,access,kind,enrollment)
                VALUES ('Clock test','restricted','main','invitation') RETURNING id""")
    )
    conn.execute(
        text("""UPDATE simulation.clocks SET observed_at=:base,operational_us=:start,
                    next_tick_us=:due,speed=:speed,tick_seconds=:tick WHERE world_id=:world"""),
        dict(
            base=BASE,
            start=start,
            due=start + tick * 1_000_000,
            speed=speed,
            tick=tick,
            world=identity,
        ),
    )
    return identity


@INTEGRATION
def test_clock_replay_speed_pause_and_restart() -> None:
    with engine.connect() as conn, conn.begin() as txn:
        conn.execute(text("UPDATE simulation.clocks SET paused=true"))
        slow, fast = world(conn), world(conn, 5)
        for identity in (slow, fast):
            enqueue_sample(conn, identity, "same", 5000)
            enqueue_sample(conn, identity, "same", 5000)
        with pytest.raises(ValueError):
            enqueue_sample(conn, fast, "same", 10000)
        due = reading(5)
        assert advance_one(conn, due, 10) is not None
        assert advance_one(conn, due, 10) is not None
        assert advance_one(conn, due, 10) is None
        clocks = conn.execute(
            text("""SELECT elapsed_ms,technology_ms FROM simulation.clocks
                    WHERE world_id IN (:slow,:fast) ORDER BY speed"""),
            {"slow": slow, "fast": fast},
        ).all()
        assert clocks == [(5000, 5000), (25000, 5000)]
        samples = (
            conn.execute(
                text("SELECT sample FROM simulation.events WHERE world_id IN (:slow,:fast)"),
                {"slow": slow, "fast": fast},
            )
            .scalars()
            .all()
        )
        assert samples == [seed_sample(0, "same")] * 2
        conn.execute(
            text("UPDATE simulation.clocks SET paused=true WHERE world_id=:id"), {"id": slow}
        )
        resumed = reading(10, BASE + timedelta(hours=12))
        result = advance_one(conn, resumed, 10)
        assert result == (fast, 5_000_000, 0)
        assert (
            conn.scalar(
                text("SELECT elapsed_ms FROM simulation.clocks WHERE world_id=:id"), {"id": slow}
            )
            == 5000
        )
        txn.rollback()


@INTEGRATION
def test_interrupted_transaction_and_world_lock() -> None:
    # Production wall time never reaches this fixture before the controlled processors.
    baseline = 10**15
    due = Reading(BASE, baseline + 5_000_000, True)
    with engine.begin() as conn:
        identity = world(conn, start=baseline)
        enqueue_sample(conn, identity, "recover", 5000)

    def contender():
        with engine.begin() as conn:
            return advance_one(conn, due, 1)

    try:
        with engine.begin() as blocker:
            blocker.execute(
                text("SELECT id FROM worlds.worlds WHERE id<>:world FOR NO KEY UPDATE"),
                {"world": identity},
            )
            with engine.connect() as conn, conn.begin() as abandoned:
                assert advance_one(conn, due, 1) == (identity, 5_000_000, 1)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    assert pool.submit(contender).result(timeout=5) is None
                abandoned.rollback()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: contender(), range(2)))
            assert results.count((identity, 5_000_000, 1)) == results.count(None) == 1
            assert (
                blocker.scalar(
                    text("SELECT count(*) FROM simulation.events WHERE world_id=:id"),
                    {"id": identity},
                )
                == 1
            )
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM worlds.worlds WHERE id=:id"), {"id": identity})


@INTEGRATION
def test_simulation_authorization_and_maintenance() -> None:
    with TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin:
        create_login(admin, "administrator")
        name = f"Simulation {uuid4()}"
        first = admin.post("/admin/worlds", json={"name": name, "access": "open"}).json()["id"]
        second = admin.post("/admin/worlds", json={"name": name}).json()["id"]
        path = f"/admin/worlds/{first}/simulation"
        contracts = admin.get("/openapi.json").json()["paths"]
        write = contracts["/api/v1/admin/worlds/{world_id}/simulation"]["patch"]
        assert write["security"] == [{"APIKeyCookie": []}]
        assert any(p["name"] == "X-Homelab-Request" and p["required"] for p in write["parameters"])
        assert write["requestBody"]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/Control"
        }
        clock = admin.get(path).json()
        paused = admin.patch(path, json={"paused": True, "speed": 5, "version": clock["version"]})
        assert paused.status_code == 200 and paused.json()["status"] == "paused"
        assert (
            admin.patch(path, json={"paused": False, "version": clock["version"]}).status_code
            == 409
        )
        assert (
            admin.patch(
                path, json={"version": paused.json()["version"], "elapsed_ms": 1000}
            ).status_code
            == 422
        )
        with TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as player:
            create_login(player)
            assert player.get(f"/worlds/{first}/simulation").status_code == 404
            assert player.post(f"/worlds/{first}/entry").status_code == 200
            assert player.get(f"/worlds/{first}/simulation").json()["status"] == "paused"
            assert player.get(f"/worlds/{second}/simulation").status_code == 404
            assert player.get(f"{path}/events").status_code == 404
            assert admin.get(f"{path}/events").status_code == 200
            assert (
                player.patch(
                    path, json={"paused": False, "version": paused.json()["version"]}
                ).status_code
                == 404
            )
        assert admin.patch(
            path, json={"paused": False, "version": paused.json()["version"]}
        ).json()["status"] in {"running", "delayed"}


@INTEGRATION
@pytest.mark.parametrize("delay", [6, 11])
def test_sustained_delay_and_wall_discontinuities(delay: int) -> None:
    with engine.connect() as conn, conn.begin() as txn:
        conn.execute(text("SET LOCAL TIME ZONE 'Europe/Berlin'"))
        walls = conn.execute(
            text("""
            SELECT '2026-03-29 01:59:58+01'::timestamptz,
                   '2026-03-29 03:00:03+02'::timestamptz,
                   '2026-10-25 02:59:58+02'::timestamptz,
                   '2026-10-25 02:00:03+01'::timestamptz
        """)
        ).one()
        assert (walls[1].astimezone(UTC) - walls[0].astimezone(UTC)).total_seconds() == 5
        assert (walls[3].astimezone(UTC) - walls[2].astimezone(UTC)).total_seconds() == 5
        conn.execute(text("UPDATE simulation.clocks SET paused=true"))
        identity = world(conn, speed=5)
        for i in range(1, 11):
            instant = reading(i * delay + 0.0007, walls[(i - 1) % len(walls)])
            assert advance_one(conn, instant, 32) is not None
        values = conn.execute(
            text("""SELECT elapsed_ms, elapsed_remainder_us, technology_ms, technology_remainder_us
                    FROM simulation.clocks WHERE world_id=:id"""),
            dict(id=identity),
        ).one()
        assert values == (delay * 50_000 + 3, 500, delay * 10_000, 700)
        txn.rollback()


@INTEGRATION
def test_durable_continuity_replacement_gap_and_database_restart() -> None:
    with engine.connect() as conn, conn.begin() as txn:
        conn.execute(text("SET LOCAL TIME ZONE 'Europe/Berlin'"))
        conn.execute(text("UPDATE simulation.continuity SET boot_id=NULL,operational_us=0"))
        assert observe(conn, "host", publish=True, monotonic_us=100_000_000).operational_us == 0
        # Independent publisher samples are shared, including over a replacement.
        assert (
            observe(conn, "host", publish=True, monotonic_us=106_000_123).operational_us
            == 6_000_123
        )
        assert (
            observe(conn, "host", publish=True, monotonic_us=117_000_123).operational_us
            == 17_000_123
        )
        conn.execute(
            text("""UPDATE simulation.continuity
                    SET wall_at=wall_at+interval '1 hour'""")
        )
        assert (
            observe(conn, "host", publish=True, monotonic_us=118_000_123).operational_us
            == 18_000_123
        )
        conn.execute(
            text("""UPDATE simulation.continuity
                    SET wall_at=wall_at-interval '2 hours'""")
        )
        assert (
            observe(conn, "host", publish=True, monotonic_us=119_000_123).operational_us
            == 19_000_123
        )
        assert (
            observe(conn, "host", publish=True, monotonic_us=150_000_000).operational_us
            == 19_000_123
        )
        conn.execute(
            text("""UPDATE simulation.continuity
                    SET database_started=database_started-interval '1 second'""")
        )
        assert (
            observe(conn, "host", publish=True, monotonic_us=151_000_000).operational_us
            == 19_000_123
        )
        txn.rollback()


@INTEGRATION
def test_fair_backlog_at_maximum_speed_and_tick() -> None:
    with engine.connect() as conn, conn.begin() as txn:
        conn.execute(text("UPDATE simulation.clocks SET paused=true"))
        identity = world(conn, speed=100, tick=300)
        peer = world(conn, tick=300)
        for _ in range(5):
            advance_one(conn, reading(300), 32)
        assert advance_one(conn, reading(300), 32) is None
        count, ticks, elapsed = conn.execute(
            text("""SELECT count(e.id), c.tick_count,c.elapsed_ms FROM simulation.clocks c
                    LEFT JOIN simulation.events e USING (world_id) WHERE c.world_id=:world
                    GROUP BY c.world_id"""),
            dict(world=identity),
        ).one()
        assert (count, ticks, elapsed) == (100, 1, 30_000_000)
        assert (
            conn.scalar(
                text("SELECT tick_count FROM simulation.clocks WHERE world_id=:world"),
                dict(world=peer),
            )
            == 1
        )
        txn.rollback()


@INTEGRATION
def test_recurring_ties_and_quarantine(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.simulation import engine as simulation

    complete = simulation._complete

    def fail_one(conn, clock, task, instant):
        complete(conn, clock, task, instant)
        if task.task_key == "poison":
            raise ValueError("synthetic handler failure after its writes")

    monkeypatch.setattr(simulation, "_complete", fail_one)
    with engine.connect() as conn, conn.begin() as txn:
        conn.execute(text("UPDATE simulation.clocks SET paused=true"))
        identity = world(conn)
        peer = world(conn)
        enqueue_sample(conn, identity, "series-one", 1000, 2000)
        enqueue_sample(conn, identity, "series-two", 2000, 1000)
        enqueue_sample(conn, identity, "periodic:3000", 3000)
        enqueue_sample(conn, identity, "poison", 0)
        with pytest.raises(ValueError, match="Reserved"):
            enqueue_sample(conn, identity, "occurrence:forged", 0)
        for seconds in (5, 6, 8, 10):
            while advance_one(conn, reading(seconds), 32) is not None:
                pass
        records = conn.execute(
            text("""SELECT t.failures,t.quarantined_at,e.id FROM simulation.tasks t
                   LEFT JOIN simulation.events e USING (world_id,task_key)
                   WHERE t.world_id=:world AND t.task_key='poison'"""),
            dict(world=identity),
        ).one()
        assert records == (3, BASE, None)
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM simulation.events "
                    "WHERE world_id=:world AND simulation_ms=3000"
                ),
                dict(world=identity),
            )
            == 3
        )
        assert (
            conn.scalar(
                text("SELECT tick_count FROM simulation.clocks WHERE world_id=:world"),
                dict(world=peer),
            )
            == 2
        )
        assert not progress_healthy(conn, reading(10), 15_000_000)
        conn.execute(text("UPDATE simulation.clocks SET paused=true"))
        assert progress_healthy(conn, Reading(BASE, 10_000_000, False), 15_000_000)
        txn.rollback()


@INTEGRATION
def test_controls_settle_old_speed_and_preserve_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.simulation import routes

    baseline = 10**15
    instants = iter(
        Reading(BASE, baseline + period, True)
        for period in (4_000_700, 6_000_900, 100_000_000, 101_000_000)
    )
    monkeypatch.setattr(routes, "observe", lambda *args, **kwargs: next(instants))
    with TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin:
        create_login(admin, "administrator")
        identity = admin.post("/admin/worlds", json={"name": "Transition test"}).json()["id"]
        # Keep the real worker out of this controlled timeline.
        with engine.begin() as conn:
            conn.execute(
                text("""UPDATE simulation.clocks SET operational_us=:baseline,
                        next_tick_us=:baseline+5000000
                        WHERE world_id=:world"""),
                dict(world=identity, baseline=baseline),
            )
        path = f"/admin/worlds/{identity}/simulation"
        clock = admin.get(path).json()

        def change(**values):
            response = admin.patch(path, json={"version": clock["version"], **values})
            assert response.status_code == 200
            return response.json()

        noop = change(speed=1)
        assert noop["version"] == clock["version"] and noop["observed_at"] == clock["observed_at"]
        clock = change(speed=5)
        assert clock["elapsed_ms"] == 4000
        clock = change(paused=True)
        assert (clock["elapsed_ms"], clock["technology_ms"]) == (14001, 6000)
        clock = change(paused=False)
        assert clock["elapsed_ms"] == 14001
        clock = change(speed=1)
        assert (clock["elapsed_ms"], clock["technology_ms"]) == (19001, 7000)


@INTEGRATION
def test_progress_distinguishes_stalled_work_from_idle_deployment() -> None:
    with engine.connect() as conn, conn.begin() as txn:
        conn.execute(text("UPDATE simulation.clocks SET paused=true"))
        assert progress_healthy(conn, reading(100), 15_000_000)
        identity = world(conn)
        assert not progress_healthy(conn, reading(100), 15_000_000)
        assert advance_one(conn, reading(100), 32) == (identity, 100_000_000, 0)
        assert progress_healthy(conn, reading(100), 15_000_000)
        assert not progress_healthy(conn, Reading(BASE, 100_000_000, False), 15_000_000)
        conn.execute(
            text("UPDATE simulation.clocks SET paused=true WHERE world_id=:id"), dict(id=identity)
        )
        assert progress_healthy(conn, Reading(BASE, 100_000_000, False), 15_000_000)
        txn.rollback()


@INTEGRATION
def test_transient_handler_failure_retries_after_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.simulation import engine as simulation

    baseline = 10**15
    with engine.begin() as conn:
        identity = world(conn, start=baseline)
        enqueue_sample(conn, identity, "retry", 5000)
    try:
        # Keep unrelated fixture worlds out of the manually stepped timeline while
        # allowing the target world to be claimed from separate transactions.
        with engine.begin() as blocker:
            blocker.execute(
                text("SELECT id FROM worlds.worlds WHERE id<>:world FOR NO KEY UPDATE"),
                dict(world=identity),
            )
            first = Reading(BASE, baseline + 5_000_000, True)
            complete = simulation._complete

            def fail_after_writes(conn, clock, task, instant):
                complete(conn, clock, task, instant)
                raise ValueError("synthetic transaction interruption within the handler")

            with monkeypatch.context() as patch:
                patch.setattr(simulation, "_complete", fail_after_writes)
                with engine.begin() as conn:
                    assert advance_one(conn, first, 32) == (identity, 5_000_000, 0)
            with engine.begin() as conn:
                assert advance_one(conn, first, 32) is None
                retry = Reading(BASE, first.operational_us + 1_000_000, True)
                assert advance_one(conn, retry, 32) == (identity, 0, 1)
            with engine.begin() as conn:
                assert advance_one(conn, retry, 32) is None
                event = conn.execute(
                    text("""SELECT t.failures,e.sample FROM simulation.tasks t
                        JOIN simulation.events e USING (world_id,task_key)
                        WHERE t.world_id=:world AND t.task_key='retry'"""),
                    dict(world=identity),
                ).one()
                assert event == (1, seed_sample(0, "retry"))
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM worlds.worlds WHERE id=:id"), dict(id=identity))


@INTEGRATION
def test_deactivation_settles_and_reactivation_excludes_inactive_time(monkeypatch):
    from app.platform import worlds

    baseline = 10**15
    seconds = 299
    monkeypatch.setattr(
        worlds, "observe", lambda *_args, **_kw: Reading(BASE, baseline + seconds * 1_000_000, True)
    )
    with TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin:
        create_login(admin, "administrator")
        created = admin.post("/admin/worlds", json={"name": "Lifecycle"}).json()
        world_id = created["id"]
        path = f"/admin/worlds/{world_id}"
        with engine.begin() as conn:
            conn.execute(
                text("""UPDATE simulation.clocks SET operational_us=:base,
                       next_tick_us=:base+300000000,
                       speed=5,tick_seconds=300,elapsed_ms=0,technology_ms=0,
                       elapsed_remainder_us=0,technology_remainder_us=0 WHERE world_id=:world"""),
                dict(base=baseline, world=world_id),
            )

        def fail_update(*args, **kwargs):
            raise RuntimeError("synthetic rollback")

        payload = dict(
            name=created["name"],
            access=created["access"],
            kind=created["kind"],
            active=False,
            version=created["version"],
        )
        with monkeypatch.context() as patch:
            patch.setattr(worlds, "audit", fail_update)
            with pytest.raises(RuntimeError, match="synthetic rollback"):
                admin.put(path, json=payload)
        with engine.connect() as conn:
            assert conn.execute(
                text("""SELECT w.active,c.elapsed_ms,c.technology_ms FROM simulation.clocks c
                       JOIN worlds.worlds w ON w.id=c.world_id WHERE w.id=:id"""),
                dict(id=world_id),
            ).one() == (True, 0, 0)

        deactivated = admin.put(path, json=payload)
        assert deactivated.status_code == 200
        seconds = 359
        reactivated = admin.put(
            path, json=dict(payload, active=True, version=deactivated.json()["version"])
        )
        assert reactivated.status_code == 200
        with engine.connect() as conn:
            assert conn.execute(
                text("""SELECT elapsed_ms,technology_ms,operational_us
                        FROM simulation.clocks WHERE world_id=:id"""),
                dict(id=world_id),
            ).one() == (1_495_000, 299_000, baseline + 359_000_000)


@INTEGRATION
def test_progress_detects_undispatched_work_while_world_locked() -> None:
    with engine.begin() as conn:
        baseline = conn.scalar(text("SELECT operational_us FROM simulation.continuity"))
        identity = world(conn, start=baseline + 10**12, tick=300)
        enqueue_sample(conn, identity, "first-task", 0)
    try:
        with engine.begin() as locker:
            locker.execute(
                text("SELECT id FROM worlds.worlds WHERE id=:id FOR NO KEY UPDATE"),
                dict(id=identity),
            )
            with engine.connect() as monitor:
                monitor.execute(
                    text("UPDATE simulation.clocks SET paused=true WHERE world_id<>:id"),
                    dict(id=identity),
                )
                first = monitor.scalar(
                    text("SELECT backlog_since_us FROM simulation.clocks WHERE world_id=:id"),
                    dict(id=identity),
                )
                assert progress_healthy(monitor, Reading(BASE, first, True), 15_000_000)
                assert not progress_healthy(
                    monitor, Reading(BASE, first + 16_000_000, True), 15_000_000
                )
                assert (
                    monitor.scalar(
                        text("SELECT count(*) FROM simulation.events WHERE world_id=:id"),
                        dict(id=identity),
                    )
                    == 0
                )
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM worlds.worlds WHERE id=:id"), dict(id=identity))
