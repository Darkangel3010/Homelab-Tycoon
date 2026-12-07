"""PostgreSQL contention, session replacement and lifecycle cutover regression tests."""

from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from importlib import import_module
from threading import Barrier, Event

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import text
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
            publisher = continuity.register(session, "test")
        now += 1_234_567
        publisher.record(session)
    with clock_database.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        with pytest.raises(DBAPIError, match="Reconcile"), conn.begin_nested():
            revision.downgrade()
        assert continuity.publish(conn).operational_us == 1_234_567
        revision.downgrade()
        revision.upgrade()
        assert continuity.control_boundary(conn).operational_us == 1_234_567


def test_remote_control_requires_a_post_request_sample(clock_database, monkeypatch):
    first_read = Event()
    read_evidence = continuity._evidence

    def signal_read(conn, cursor):
        snapshot = read_evidence(conn, cursor)
        first_read.set()
        return snapshot

    def remote_control():
        with clock_database.begin() as conn:
            return continuity.control_boundary(conn)

    with clock_database.connect() as session, ThreadPoolExecutor(max_workers=1) as pool:
        with session.begin():
            publisher = continuity.register(session, "other-host")
        start = publisher.last_us
        monkeypatch.setattr(continuity, "_evidence", signal_read)
        boundary = pool.submit(remote_control)
        assert first_read.wait(2)
        assert not boundary.done()
        publisher.record(session)
        assert boundary.result(timeout=3).operational_us == publisher.last_us - start
