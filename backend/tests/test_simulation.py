from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from os import environ
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

from app.db.session import engine
from app.main import app
from app.simulation.engine import advance_one, enqueue_sample, seed_sample
from tests.test_platform import HEADERS, create_login

BASE = datetime(2001, 1, 1, tzinfo=UTC)
INTEGRATION = pytest.mark.skipif(
    environ.get("HT_PLATFORM_INTEGRATION") != "1", reason="requires PostgreSQL and Valkey"
)


def test_seeded_events_are_stable() -> None:
    assert seed_sample(19, "example") == seed_sample(19, "example")
    assert seed_sample(19, "example") != seed_sample(20, "example")
    assert seed_sample(19, "example") != seed_sample(19, "other")


def world(conn: Connection, speed: int = 1, start: datetime = BASE):
    identity = conn.scalar(
        text("""INSERT INTO worlds.worlds (name,access,kind,enrollment)
                VALUES ('Clock test','restricted','main','invitation') RETURNING id""")
    )
    conn.execute(
        text("""UPDATE simulation.clocks SET observed_at=:base,next_tick_at=:due,speed=:speed
                WHERE world_id=:world"""),
        {"base": start, "due": start + timedelta(seconds=5), "world": identity, "speed": speed},
    )
    return identity


@INTEGRATION
def test_clock_replay_speed_pause_and_restart() -> None:
    with engine.connect() as conn, conn.begin() as txn:
        slow, fast = world(conn), world(conn, 5)
        for identity in (slow, fast):
            enqueue_sample(conn, identity, "same", 5000)
            enqueue_sample(conn, identity, "same", 5000)
        with pytest.raises(ValueError):
            enqueue_sample(conn, fast, "same", 10000)
        due = BASE + timedelta(seconds=5)
        assert advance_one(conn, due, BASE, 10) is not None
        assert advance_one(conn, due, BASE, 10) is not None
        assert advance_one(conn, due, BASE, 10) is None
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
        resumed = due + timedelta(hours=12)
        result = advance_one(conn, resumed, resumed, 10)
        assert result == (fast, 0, 0)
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
    baseline = datetime(2099, 1, 1, tzinfo=UTC)
    due = baseline + timedelta(seconds=5)
    with engine.begin() as conn:
        identity = world(conn, start=baseline)
        enqueue_sample(conn, identity, "recover", 5000)

    def contender():
        with engine.begin() as conn:
            return advance_one(conn, due, baseline, 1)

    try:
        with engine.begin() as blocker:
            blocker.execute(
                text("SELECT id FROM worlds.worlds WHERE id<>:world FOR NO KEY UPDATE"),
                {"world": identity},
            )
            with engine.connect() as conn, conn.begin() as abandoned:
                assert advance_one(conn, due, baseline, 1) == (identity, 5000, 1)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    assert pool.submit(contender).result(timeout=5) is None
                abandoned.rollback()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: contender(), range(2)))
            assert results.count((identity, 5000, 1)) == results.count(None) == 1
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
        assert (
            admin.patch(path, json={"paused": False, "version": paused.json()["version"]}).json()[
                "status"
            ]
            == "running"
        )
