from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from importlib import import_module
from threading import Event
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import Connection, RowMapping, create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.pool import NullPool

from app.db.session import engine
from app.main import app
from app.simulation import routes
from app.simulation.continuity import Reading
from app.simulation.engine import settle_clock
from app.simulation.technology import elapsed_us, position
from tests.test_platform import HEADERS, create_login
from tests.test_simulation import BASE, INTEGRATION, world

FORTNIGHT = 14 * 86400
ORIGIN = 10**16


def clock(conn: Connection, identity: UUID) -> RowMapping:
    return (
        conn.execute(
            text("SELECT * FROM simulation.clocks WHERE world_id=:world"), dict(world=identity)
        )
        .mappings()
        .one()
    )


@pytest.fixture
def migration_database():
    name = f"technology_migration_{uuid4().hex}"
    # Database creation and removal may wait for a checkpoint. Keep this allowance
    # limited to the fixture's administrative connection.
    with create_engine(
        engine.url,
        poolclass=NullPool,
        isolation_level="AUTOCOMMIT",
        connect_args={"options": "-c statement_timeout=30000"},
    ).connect() as admin:
        admin.exec_driver_sql(f"CREATE DATABASE {name}")
        isolated = create_engine(engine.url.set(database=name), poolclass=NullPool)
        try:
            yield isolated
        finally:
            isolated.dispose()
            admin.exec_driver_sql(f"DROP DATABASE {name}")


@INTEGRATION
def test_legacy_technology_migration_round_trip(migration_database) -> None:
    revision = import_module("migrations.versions.20261206_0007_technology_pace")
    scripts = ScriptDirectory.from_config(Config("alembic.ini"))
    with migration_database.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            for script in reversed(list(scripts.walk_revisions("base", "20261206_0006"))):
                script.module.upgrade()
            identity = world(conn, start=ORIGIN)
            conn.execute(
                text("""UPDATE simulation.clocks SET technology_ms=:elapsed,
                            technology_remainder_us=991 WHERE world_id=:world"""),
                dict(world=identity, elapsed=FORTNIGHT * 1500),
            )
            revision.upgrade()
            migrated = clock(conn, identity)
            assert migrated.technology_year_seconds == FORTNIGHT
            expected = Fraction(3, 2) + Fraction(991, FORTNIGHT * 1_000_000)
            assert position(migrated, elapsed_us(migrated)) == expected
            assert migrated.start_year + int(expected) == 2001
            revision.downgrade()
            assert elapsed_us(clock(conn, identity)) == FORTNIGHT * 1_500_000 + 991
            revision.upgrade()
            conn.execute(
                text("""UPDATE simulation.clocks SET technology_release_floor=2005
                        WHERE world_id=:world"""),
                dict(world=identity),
            )
            with pytest.raises(DBAPIError, match="Cannot downgrade"), conn.begin_nested():
                revision.downgrade()


@pytest.fixture
def technology_world():
    with TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin:
        create_login(admin, "administrator")
        identity = UUID(admin.post("/admin/worlds", json={"name": "Technology test"}).json()["id"])
        with engine.begin() as conn:
            conn.execute(
                text("""UPDATE simulation.clocks SET operational_us=:base,
                        next_tick_us=:base+5000000,
                        elapsed_ms=0,technology_ms=0,elapsed_remainder_us=0,technology_remainder_us=0
                        WHERE world_id=:world"""),
                dict(base=ORIGIN, world=identity),
            )
        yield admin, identity, f"/admin/worlds/{identity}/simulation"


def edit(admin: TestClient, path: str, version: int, **settings) -> dict:
    response = admin.patch(path, json=dict(version=version, **settings))
    assert response.status_code == 200, response.text
    return response.json()


@INTEGRATION
@pytest.mark.parametrize("year_fraction", [Fraction(1), Fraction(1, 2)])
def test_prospective_pace_switch_preserves_exact_position_and_gates(
    technology_world, monkeypatch: pytest.MonkeyPatch, year_fraction: Fraction
) -> None:
    admin, identity, path = technology_world
    rate_us = FORTNIGHT * 1_000_000
    boundary = int(rate_us * year_fraction)
    readings = iter([boundary, boundary + 2 * rate_us, boundary + 2 * rate_us])
    monkeypatch.setattr(
        routes, "observe", lambda *_args, **_kw: Reading(BASE, ORIGIN + next(readings), True)
    )
    original = admin.get(path).json()
    paced = edit(admin, path, original["version"], technology_year_seconds=2 * FORTNIGHT)
    assert paced["technology_year"] == 2000 + int(year_fraction)
    with engine.connect() as conn:
        current = clock(conn, identity)
        assert (
            Fraction(int(current.technology_base_num), int(current.technology_base_den))
            == year_fraction
        )
        assert current.next_tick_us == ORIGIN + 5_000_000
    faster = edit(admin, path, paced["version"], technology_year_seconds=FORTNIGHT)
    assert faster["technology_year"] == 2001 + int(year_fraction)
    shifted = edit(admin, path, faster["version"], start_year=1900)
    assert shifted["technology_year"] == 1901 + int(year_fraction)
    assert shifted["technology_release_year"] == faster["technology_release_year"]
    noop = edit(admin, path, shifted["version"], technology_year_seconds=FORTNIGHT)
    assert noop == {**shifted, "real_time": noop["real_time"], "next_tick_at": noop["next_tick_at"]}
    pace_events = [
        event
        for event in admin.get("/admin/audit").json()
        if event["world_id"] == str(identity) and event["action"] == "world.technology_pace_changed"
    ]
    assert [
        (event["previous_technology_year_seconds"], event["new_technology_year_seconds"])
        for event in pace_events
    ] == [(2 * FORTNIGHT, FORTNIGHT), (FORTNIGHT, 2 * FORTNIGHT)]


@INTEGRATION
def test_repeated_pace_changes_pause_and_recovery(
    technology_world, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, identity, path = technology_world
    versions = admin.get(path).json()
    now = ORIGIN
    monkeypatch.setattr(routes, "observe", lambda *_args, **_kw: Reading(BASE, now, True))
    expected = Fraction(0)
    rate = FORTNIGHT
    for new_rate in (60, 127, 31536000, 127, 60, FORTNIGHT):
        now += 1_234_567
        expected += Fraction(1_234_567, rate * 1_000_000)
        versions = edit(admin, path, versions["version"], technology_year_seconds=new_rate, speed=5)
        rate = new_rate
    versions = edit(admin, path, versions["version"], paused=True)
    old_technology_ms = versions["technology_ms"]
    now += 10**12
    versions = edit(admin, path, versions["version"], technology_year_seconds=60)
    assert versions["technology_ms"] == old_technology_ms
    versions = edit(admin, path, versions["version"], paused=False)
    assert versions["technology_ms"] == old_technology_ms
    before_simulation = versions["elapsed_ms"]
    # A new worker transaction loads the persisted rational anchor after recovery.
    with engine.begin() as conn:
        recovered = clock(conn, identity)
        settle_clock(conn, recovered, Reading(BASE, now + 6_000_321, True), tick=True)
    with engine.connect() as conn:
        settled = clock(conn, identity)
        assert position(settled, elapsed_us(settled)) == expected + Fraction(6_000_321, 60_000_000)
        assert settled.elapsed_ms - before_simulation in {30_001, 30_002}


@INTEGRATION
def test_pace_change_serializes_with_worker(
    technology_world, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin, identity, path = technology_world
    original = admin.get(path).json()
    request_started = Event()
    manage_world = routes.manage_world

    def signal_then_lock(*args):
        request_started.set()
        return manage_world(*args)

    monkeypatch.setattr(routes, "manage_world", signal_then_lock)
    monkeypatch.setattr(
        routes, "observe", lambda *_args, **_kw: Reading(BASE, ORIGIN + 15_000_001, True)
    )
    with ThreadPoolExecutor(max_workers=1) as pool:
        with engine.begin() as conn:
            conn.execute(
                text("SELECT id FROM worlds.worlds WHERE id=:world FOR NO KEY UPDATE"),
                dict(world=identity),
            )
            settle_clock(
                conn, clock(conn, identity), Reading(BASE, ORIGIN + 10_000_000, True), tick=True
            )
            response = pool.submit(
                edit, admin, path, original["version"], technology_year_seconds=60
            )
            assert request_started.wait(1)
            assert not response.done()
        assert response.result(timeout=3)["technology_ms"] == 15_000
    with engine.connect() as conn:
        changed = clock(conn, identity)
        assert position(changed, elapsed_us(changed)) == Fraction(15_000_001, FORTNIGHT * 1_000_000)


@INTEGRATION
def test_world_creation_sets_initial_era_without_reaching_default() -> None:
    with TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin:
        create_login(admin, "administrator")
        invalid = admin.post("/admin/worlds", json={"name": "Invalid era", "start_year": 1899})
        assert invalid.status_code == 422
        created = admin.post("/admin/worlds", json={"name": "Earlier era", "start_year": 1998})
        assert created.status_code == 201
        path = f"/admin/worlds/{created.json()['id']}/simulation"
        first = admin.get(path).json()
        assert (first["technology_year"], first["technology_release_year"], first["version"]) == (
            1998,
            1998,
            1,
        )
        later = edit(admin, path, first["version"], start_year=1997)
        assert (later["technology_year"], later["technology_release_year"]) == (1997, 1998)


@INTEGRATION
def test_publisher_retains_session_after_statement_timeout(migration_database, monkeypatch) -> None:
    from app.simulation import worker

    scripts = ScriptDirectory.from_config(Config("alembic.ini"))
    with migration_database.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            for script in reversed(list(scripts.walk_revisions("base", "head"))):
                script.module.upgrade()

    sampled = Event()
    timed_out = Event()
    recovered = Event()
    observe = worker.observe
    publication = []

    def sample(conn, *args, **kwargs):
        conn.exec_driver_sql("SET LOCAL statement_timeout = '80ms'")
        try:
            result = observe(conn, *args, **kwargs)
        except DBAPIError:
            timed_out.set()
            raise
        state = conn.execute(
            text("SELECT pg_backend_pid(),monotonic_us,operational_us FROM simulation.continuity")
        ).one()
        publication.append(state)
        sampled.set()
        if timed_out.is_set():
            recovered.set()
        return result

    monkeypatch.setattr(worker, "engine", migration_database)
    monkeypatch.setattr(worker, "SAMPLE_SECONDS", 0.02)
    monkeypatch.setattr(worker, "observe", sample)
    stop = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        publisher = pool.submit(worker.publish_until_stop, stop, "review-clock")
        try:
            assert sampled.wait(3)
            with migration_database.begin() as lock:
                before = lock.execute(
                    text("SELECT monotonic_us,operational_us FROM simulation.continuity FOR UPDATE")
                ).one()
                assert timed_out.wait(3)
            assert recovered.wait(3)
        finally:
            stop.set()
            publisher.result(timeout=3)
    pid, mono, credit = publication[-1]
    assert pid == publication[0][0]
    assert credit - before.operational_us == mono - before.monotonic_us

    # A true disconnect starts a new segment and leaves previously committed credit intact.
    restart_stop = Event()
    sampled.clear()
    next_sample = len(publication)
    with ThreadPoolExecutor(max_workers=1) as pool:
        restarted = pool.submit(worker.publish_until_stop, restart_stop, "review-clock")
        try:
            assert sampled.wait(3)
        finally:
            restart_stop.set()
            restarted.result(timeout=3)
    assert publication[next_sample][0] != pid
    assert publication[next_sample].operational_us == credit
