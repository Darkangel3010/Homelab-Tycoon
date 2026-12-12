"""PostgreSQL contention, session replacement and lifecycle cutover regression tests."""

from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from importlib import import_module
from threading import Barrier, Event, local
from time import monotonic, sleep

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from app.main import app
from app.platform import security
from app.simulation import continuity
from app.simulation.engine import advance_one, enqueue_sample
from app.simulation.technology import elapsed_us, position
from tests import test_platform
from tests.test_platform import HEADERS, create_login
from tests.test_simulation import INTEGRATION, reading, world
from tests.test_technology import clock

pytestmark = INTEGRATION


@pytest.mark.parametrize("joining_first", [False, True])
def test_overlapping_publishers_after_lease_and_timeouts(
    clock_database, monkeypatch, joining_first
):
    now = 100_000_000
    monkeypatch.setattr(continuity, "monotonic_us", lambda: now)
    with clock_database.connect() as incumbent, clock_database.connect() as replacement:
        with incumbent.begin():
            first = continuity.register(incumbent, "test-boot")
        # Eight genuine two-second statement timeouts on one continuously registered
        # session. Record each observation while the shared projection is unavailable.
        with clock_database.begin() as locker:
            locker.exec_driver_sql("SELECT singleton FROM simulation.continuity FOR UPDATE")
            for _ in range(8):
                now += 2_500_001
                first.record(incumbent)
                with pytest.raises(DBAPIError) as timeout, incumbent.begin():
                    incumbent.exec_driver_sql("SET LOCAL statement_timeout = '2s'")
                    continuity.publish(incumbent)
                assert timeout.value.orig.sqlstate == "57014"
        if not joining_first:
            with incumbent.begin():
                assert continuity.publish(incumbent).operational_us == now - 100_000_000
        with replacement.begin():
            successor = continuity.register(replacement, "test-boot")
            assert continuity.publish(replacement).operational_us == 20_000_008
        # The old process exits after recording a sample but BEFORE projecting it.
        now += 3_000_007
        first.record(incumbent)
        incumbent.close()
        now += 2_000_009
        successor.record(replacement)
        with replacement.begin() as aborted:
            assert continuity.publish(replacement).operational_us == 25_000_024
            aborted.rollback()
        with replacement.begin():
            assert continuity.publish(replacement).operational_us == 25_000_024
            assert continuity.publish(replacement).operational_us == 25_000_024
    now += 100_000_000
    with clock_database.begin() as restart:
        continuity.register(restart, "test-boot")
        assert continuity.publish(restart).operational_us == 25_000_024


def test_late_evidence_cannot_cross_a_control_boundary(clock_database, monkeypatch):
    now = 100_000_000
    monkeypatch.setattr(continuity, "monotonic_us", lambda: now)
    monkeypatch.setattr(continuity, "boot_id", lambda: "test-boot")
    with clock_database.connect() as incumbent, clock_database.connect() as peer:
        with incumbent.begin():
            first = continuity.register(incumbent, "test-boot")
        # Even the witness write can roll back. The peer must leave the unresolved
        # hole open, including after publishing its own fresh sample.
        with clock_database.begin() as locker:
            locker.execute(
                text("SELECT id FROM simulation.publishers WHERE id=:id FOR UPDATE"),
                dict(id=first.id),
            )
            for _ in range(3):
                now += 6_000_000
                with incumbent.begin():
                    incumbent.exec_driver_sql("SET lock_timeout='50ms'")
                with pytest.raises(DBAPIError) as timeout:
                    first.record(incumbent)
                assert timeout.value.orig.sqlstate == "55P03"
            with peer.begin():
                other = continuity.register(peer, "test-boot")
            now += 1_000_000
            other.record(peer)
            with peer.begin():
                assert continuity.publish(peer).operational_us == 0
            with pytest.raises(security.PlatformError) as unavailable, peer.begin():
                continuity.control_boundary(peer)
            assert unavailable.value.status == 503
        first.record(incumbent)
        with peer.begin():
            assert continuity.control_boundary(peer).operational_us == 19_000_000


def test_concurrent_lifecycle_and_pace_use_reconciled_time(clock_database, monkeypatch):
    monkeypatch.setattr(security, "engine", clock_database)
    monkeypatch.setattr(test_platform, "engine", clock_database)
    now = 100_000_000
    monkeypatch.setattr(continuity, "monotonic_us", lambda: now)
    with (
        clock_database.connect() as session,
        TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin,
    ):
        create_login(admin, "administrator")
        with session.begin():
            publisher = continuity.register(session, continuity.boot_id())
        paths = []
        for name in ("active", "inactive", "paced"):
            response = admin.post("/admin/worlds", json={"name": name})
            assert response.status_code == 201
            paths.append("/admin/worlds/" + response.json()["id"])
        active, inactive, paced = paths

        def toggle(path, name, active, version):
            return admin.put(path, json=dict(name=name, active=active, version=version))

        def pace(version, rate):
            return admin.patch(
                paced + "/simulation", json=dict(version=version, technology_year_seconds=rate)
            )

        assert toggle(inactive, "inactive", False, 1).status_code == 200
        assert pace(1, 60).status_code == 200
        with clock_database.begin() as locker:
            locker.exec_driver_sql("SELECT singleton FROM simulation.continuity FOR UPDATE")
            for _ in range(3):
                now += 6_000_001
                publisher.record(session)
            # A request unable to acquire the projection lock rolls its entire
            # transaction back and returns the versioned retryable error.
            blocked = pace(2, 120)
            assert blocked.status_code == 503
            assert blocked.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
            assert admin.get(paced + "/simulation").json()["version"] == 2
        # All three HTTP requests precede the publisher's first successful fold.
        barrier = Barrier(3)

        def change(call, *args):
            barrier.wait(timeout=5)
            return call(*args)

        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [
                pool.submit(change, toggle, active, "active", False, 1),
                pool.submit(change, toggle, inactive, "inactive", True, 2),
                pool.submit(change, pace, 2, 120),
            ]
            assert [job.result(timeout=5).status_code for job in jobs] == [200] * 3
        now += 1_234_567
        publisher.record(session)
        assert toggle(inactive, "inactive", False, 3).status_code == 200
        assert (
            admin.patch(paced + "/simulation", json=dict(version=3, paused=True)).status_code == 200
        )
        with session.begin():
            off, on, rate = [clock(session, path.rsplit("/", 1)[1]) for path in paths]
            assert elapsed_us(off) == off.elapsed_ms * 1000 + off.elapsed_remainder_us == 18_000_003
            assert elapsed_us(on) == on.elapsed_ms * 1000 + on.elapsed_remainder_us == 1_234_567
            assert (
                session.scalar(
                    text("""SELECT count(*) FROM audit.events
                WHERE action='world.technology_pace_changed' AND world_id=:world"""),
                    dict(world=rate.world_id),
                )
                == 2
            )
            assert rate.technology_anchor_us == 18_000_003
            assert position(rate, elapsed_us(rate)) == Fraction(18_000_003, 60_000_000) + Fraction(
                1_234_567, 120_000_000
            )
        # A stale session without a fresh witness cannot authorize a transition.
        now += 20_000_000
        denied = admin.patch(paced + "/simulation", json=dict(version=4, paused=False))
        assert denied.status_code == 503
        assert denied.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
        assert admin.get(paced + "/simulation").json()["version"] == 4


def test_table_contention_yields_world_without_poisoning_series(clock_database):
    with clock_database.begin() as conn:
        target = world(conn, tick=1)
        enqueue_sample(conn, target, "healthy-series", 0, 300000)
        peer = world(conn, tick=1)
    with clock_database.begin() as maintenance:
        maintenance.exec_driver_sql("LOCK simulation.events IN SHARE MODE")
        for seconds in range(1, 9):
            seen = set()
            for _ in range(2):
                with clock_database.begin() as worker:
                    worker.exec_driver_sql("SET LOCAL statement_timeout='2s'")
                    if seconds % 2:
                        worker.exec_driver_sql("SET LOCAL lock_timeout='1900ms'")
                    identity, _, completed = advance_one(worker, reading(seconds), 1)
                    assert completed == 0
                    seen.add(identity)
            assert seen == {peer, target}
        with clock_database.connect() as conn:
            assert conn.execute(
                text("""SELECT failures,completed_at,quarantined_at FROM
                simulation.tasks WHERE world_id=:id AND task_key='healthy-series'"""),
                dict(id=target),
            ).one() == (0, None, None)
    with clock_database.begin() as conn:
        assert advance_one(conn, reading(8), 1) == (target, 0, 1)
        assert advance_one(conn, reading(8), 1) is None
        assert (
            conn.scalar(
                text("SELECT count(*) FROM simulation.events WHERE world_id=:id"), dict(id=target)
            )
            == 1
        )
        assert (
            conn.scalar(
                text("""SELECT count(*) FROM simulation.tasks WHERE world_id=:id
            AND series_key='healthy-series' AND due_ms=300000 AND completed_at IS NULL"""),
                dict(id=target),
            )
            == 1
        )


def test_evidence_downgrade_requires_drained_clock(clock_database, monkeypatch):
    revision = import_module("migrations.versions.20261207_0008_publisher_evidence")
    now = 100_000_000
    monkeypatch.setattr(continuity, "monotonic_us", lambda: now)
    with clock_database.connect() as session:
        with session.begin():
            publisher = continuity.register(session, continuity.boot_id())
        now += 1_234_567
        publisher.record(session)
    with clock_database.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        protocol = import_module("migrations.versions.20261212_0009_observation_requests")
        protocol.downgrade()
        with pytest.raises(DBAPIError, match="Reconcile"), conn.begin_nested():
            revision.downgrade()
        # Pending 0008 coverage survives the protocol round trip and is usable
        # by a new reader even though the source session has disconnected.
        protocol.upgrade()
        assert conn.scalar(text("SELECT observation_request FROM simulation.publishers")) == 0
        assert continuity.publish(conn).operational_us == 1_234_567
        protocol.downgrade()
        revision.downgrade()
        revision.upgrade()
        protocol.upgrade()
        assert continuity.control_boundary(conn).operational_us == 1_234_567


def wait_for_request(conn, ticket):
    deadline = monotonic() + 3
    while (
        conn.scalar(
            text(
                "SELECT CASE WHEN is_called THEN last_value ELSE 0 END "
                "FROM simulation.observation_requests"
            )
        )
        != ticket
    ):
        assert monotonic() < deadline
        sleep(0.01)


def world_state(conn, identity):
    params = dict(world=identity)
    return (
        clock(conn, identity),
        conn.execute(text("SELECT * FROM worlds.worlds WHERE id=:world"), params).one(),
        conn.execute(
            text("SELECT * FROM audit.events WHERE world_id=:world ORDER BY id"), params
        ).all(),
    )


def test_remote_pace_rejects_delayed_publication_and_retries(clock_database, monkeypatch):
    monkeypatch.setattr(security, "engine", clock_database)
    monkeypatch.setattr(test_platform, "engine", clock_database)
    source = local()
    real_clock = continuity.monotonic_us
    monkeypatch.setattr(continuity, "monotonic_us", lambda: getattr(source, "now", real_clock()))
    updating = Event()

    def before_write(conn, cursor, statement, parameters, context, many):
        if "UPDATE simulation.publishers SET sampled_us" in statement:
            updating.set()

    with (
        TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin,
        clock_database.connect() as session,
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        create_login(admin, "administrator")
        identity = admin.post("/admin/worlds", json={"name": "Boundary"}).json()["id"]
        path = f"/admin/worlds/{identity}/simulation"
        assert (
            admin.patch(path, json=dict(version=1, technology_year_seconds=60)).status_code == 200
        )
        source.now = 100_000_000
        with session.begin():
            publisher = continuity.register(session, "source-host")
            before = world_state(session, identity)
        event.listen(session, "before_cursor_execute", before_write)

        def delayed_write():
            source.now = 101_000_001
            publisher.record(session)

        change = dict(version=2, technology_year_seconds=120)
        with clock_database.begin() as locker:
            locker.execute(
                text("SELECT id FROM simulation.publishers WHERE id=:id FOR UPDATE"),
                dict(id=publisher.id),
            )
            publication = pool.submit(delayed_write)
            assert updating.wait(2)
            request = pool.submit(admin.patch, path, json=change)
            wait_for_request(locker, 1)
        publication.result(timeout=2)
        failed = request.result(timeout=6)
        assert failed.status_code == 503
        assert failed.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
        with session.begin():
            assert world_state(session, identity) == before
            assert session.execute(
                text("SELECT sampled_us,observation_request FROM simulation.publishers")
            ).one() == (101_000_001, 0)
        # A retry cannot use even an acknowledgement of the failed request.
        source.now = 102_000_002
        publisher.record(session)
        retry = pool.submit(admin.patch, path, json=change)
        with clock_database.begin() as observer:
            wait_for_request(observer, 2)
        source.now = 103_000_003
        publisher.record(session)
        assert retry.result(timeout=3).status_code == 200
        with session.begin():
            updated, _, audits = world_state(session, identity)
            assert updated.version == before[0].version + 1
            assert updated.technology_anchor_us == 3_000_003
            assert position(updated, elapsed_us(updated)) == Fraction(3_000_003, 60_000_000)
            assert sum(a.action == "world.technology_pace_changed" for a in audits) == 2


def test_locked_clock_allows_peer_progress_before_release(clock_database):
    with clock_database.begin() as conn:
        target = world(conn, tick=1)
        peer = world(conn, tick=1)
        conn.execute(
            text("UPDATE simulation.clocks SET last_dispatched=1 WHERE world_id=:peer"),
            dict(peer=peer),
        )
        for identity in (target, peer):
            enqueue_sample(conn, identity, "isolated-series", 1000, 300000)
    with clock_database.begin() as maintenance:
        maintenance.execute(
            text("SELECT world_id FROM simulation.clocks WHERE world_id=:id FOR NO KEY UPDATE"),
            dict(id=target),
        )
        for second in range(1, 5):
            with clock_database.begin() as worker:
                worker.exec_driver_sql("SET LOCAL lock_timeout='125ms'")
                assert advance_one(worker, reading(second), 1) == (
                    peer,
                    1_000_000,
                    int(second == 1),
                )
        assert clock(maintenance, target).tick_count == 0
        assert clock(maintenance, peer).elapsed_ms == 4000
        assert clock(maintenance, peer).tick_count == 4
    with clock_database.begin() as worker:
        assert advance_one(worker, reading(4), 1) == (target, 4_000_000, 1)
        assert advance_one(worker, reading(4), 1) is None
        for identity in (target, peer):
            assert elapsed_us(clock(worker, identity)) == 4_000_000
            assert (
                worker.scalar(
                    text("SELECT count(*) FROM simulation.events WHERE world_id=:id"),
                    dict(id=identity),
                )
                == 1
            )
            assert (
                worker.scalar(
                    text(
                        "SELECT count(*) FROM simulation.tasks WHERE world_id=:id "
                        "AND series_key='isolated-series' AND due_ms=301000 "
                        "AND completed_at IS NULL"
                    ),
                    dict(id=identity),
                )
                == 1
            )


@pytest.mark.parametrize("control", ["speed", "pause", "resume", "deactivate", "reactivate"])
def test_remote_controls_roll_back_when_publisher_disappears(clock_database, monkeypatch, control):
    monkeypatch.setattr(security, "engine", clock_database)
    monkeypatch.setattr(test_platform, "engine", clock_database)
    with (
        TestClient(app, base_url="https://testserver/api/v1", headers=HEADERS) as admin,
        clock_database.connect() as source,
        ThreadPoolExecutor(max_workers=1) as pool,
    ):
        create_login(admin, "administrator")
        identity = admin.post("/admin/worlds", json={"name": "Lifecycle"}).json()["id"]
        path = f"/admin/worlds/{identity}"
        sim = path + "/simulation"
        version = 1
        if control == "resume":
            assert admin.patch(sim, json=dict(version=1, paused=True)).status_code == 200
            version = 2
        if control == "reactivate":
            assert (
                admin.put(path, json=dict(name="Lifecycle", version=1, active=False)).status_code
                == 200
            )
            version = 2
        with source.begin():
            before = world_state(source, identity)
            continuity.register(source, "source-host")
        if control in {"deactivate", "reactivate"}:
            request = pool.submit(
                admin.put,
                path,
                json=dict(name="Lifecycle", version=version, active=control == "reactivate"),
            )
        else:
            setting = {"speed": 3} if control == "speed" else {"paused": control == "pause"}
            request = pool.submit(admin.patch, sim, json=dict(version=version, **setting))
        with clock_database.begin() as observer:
            wait_for_request(observer, 1)
        source.close()
        response = request.result(timeout=3)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
        with clock_database.begin() as observer:
            assert world_state(observer, identity) == before
            with pytest.raises(security.PlatformError) as no_source:
                continuity.control_boundary(observer)
            assert no_source.value.status == 503
