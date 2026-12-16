"""Diagnostic checkpoints, expiration and migration against real PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from importlib import import_module

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings
from app.simulation import engine, retention
from tests.test_simulation import BASE, INTEGRATION, reading, world

REVISION = "migrations.versions.20261216_0010_diagnostic_retention"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("sim_diagnostic_retention_days", 0),
        ("sim_diagnostic_max_pairs", -1),
        ("sim_diagnostic_maintenance_batch", 0),
        ("sim_diagnostic_maintenance_batch", 257),
    ],
)
def test_retention_settings_reject_invalid_bounds(key, value):
    with pytest.raises(ValidationError):
        Settings(**{key: value})


def counts(conn, identity):
    return conn.execute(
        text("""SELECT count(*) FILTER (WHERE completed_at IS NOT NULL),
                       count(*) FILTER (WHERE completed_at IS NULL)
                FROM simulation.tasks WHERE world_id=:world AND diagnostic_version=1"""),
        dict(world=identity),
    ).one()


def events(conn, identity):
    return conn.execute(
        text("""SELECT e.task_key,e.sample FROM simulation.events e
                JOIN simulation.tasks t USING (world_id,task_key)
                WHERE e.world_id=:world AND t.diagnostic_version=1 ORDER BY t.due_ms"""),
        dict(world=identity),
    ).all()


@INTEGRATION
def test_retention_cap_replay_and_commit_boundary(clock_database, monkeypatch):
    settings = Settings(sim_diagnostic_max_pairs=2)
    monkeypatch.setattr(engine, "get_settings", lambda: settings)
    with clock_database.begin() as conn:
        target = world(conn, tick=1)
        replay = world(conn, tick=1)
        conn.execute(
            text("UPDATE simulation.clocks SET paused=true WHERE world_id=:world"),
            dict(world=replay),
        )
        engine.enqueue_sample(conn, target, "protected-completion", 0)
        engine.enqueue_sample(conn, target, "protected-pending", 99_000_000)
        conn.execute(
            text("INSERT INTO audit.events(action,world_id) VALUES ('test.protected',:world)"),
            dict(world=target),
        )
        assert engine.advance_one(conn, reading(600), 32) == (target, 600_000_000, 3)
        assert counts(conn, target) == (2, 1)

    with clock_database.connect() as conn:
        assert engine.advance_one(conn, reading(900), 32) == (target, 300_000_000, 1)
        assert retention.checkpoint(conn, target).pruned_through_ms == 300000
        conn.rollback()

    with clock_database.begin() as conn:
        assert retention.checkpoint(conn, target).completed_through_ms == 600000
        assert retention.checkpoint(conn, target).pruned_through_ms == 0
        assert (
            conn.scalar(text("SELECT compacted FROM simulation.diagnostic_retention_guard"))
            is False
        )
        assert counts(conn, target) == (2, 1)

    def advance():
        with clock_database.begin() as conn:
            return engine.advance_one(conn, reading(1200), 32)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: advance(), range(2)))
    assert results.count((target, 600_000_000, 2)) == 1
    assert results.count(None) == 1

    with clock_database.begin() as conn:
        before = retention.checkpoint(conn, target)
        assert (before.completed_through_ms, before.pruned_through_ms) == (1200000, 600000)
        engine.enqueue_sample(conn, target, "periodic:300000", 300000, 300000)
        engine.enqueue_sample(conn, target, "periodic:600000", 600000, 300000)
        with pytest.raises(ValueError, match="different recurrence"):
            engine.enqueue_sample(conn, target, "periodic:300000", 300000, 10)
        assert engine.advance_one(conn, reading(1200), 32) is None
        assert counts(conn, target) == (2, 1)
        kept = events(conn, target)
        assert len(kept) == 2

        # A fresh execution from the same world-local clock and seed reproduces the values.
        settings = Settings(sim_diagnostic_max_pairs=4096)
        conn.execute(
            text("UPDATE simulation.clocks SET paused=(world_id=:world)"), dict(world=target)
        )
        assert engine.advance_one(conn, reading(1200), 32) == (replay, 1_200_000_000, 4)
        assert events(conn, replay)[-2:] == kept
        assert (
            conn.scalar(text("SELECT count(*) FROM audit.events WHERE action='test.protected'"))
            == 1
        )
        assert (
            conn.scalar(
                text("""SELECT count(*) FROM simulation.tasks
                                   WHERE world_id=:world AND diagnostic_version IS NULL"""),
                dict(world=target),
            )
            == 2
        )
        assert (
            conn.scalar(text("SELECT compacted FROM simulation.diagnostic_retention_guard")) is True
        )
        # The global downgrade guard outlives individual worlds.
        conn.execute(text("DELETE FROM audit.events WHERE action='test.protected'"))
        conn.execute(
            text("DELETE FROM worlds.worlds WHERE id IN (:target,:replay)"),
            dict(target=target, replay=replay),
        )
        revision = import_module(REVISION)
        with Operations.context(MigrationContext.configure(conn)):
            with pytest.raises(DBAPIError, match="Cannot downgrade after diagnostic compaction"):
                with conn.begin_nested():
                    revision.downgrade()


@INTEGRATION
def test_age_boundary_and_lowered_cap_drain_in_bounded_batches(clock_database, monkeypatch):
    settings = Settings(sim_diagnostic_max_pairs=16)
    monkeypatch.setattr(engine, "get_settings", lambda: settings)
    now = BASE + timedelta(days=7)
    with clock_database.begin() as conn:
        target = world(conn, tick=1)
        engine.advance_one(conn, reading(900, BASE - timedelta(microseconds=1)), 32)
        engine.advance_one(conn, reading(2100, BASE), 32)
        conn.execute(text("UPDATE simulation.clocks SET paused=true"))
        assert counts(conn, target) == (7, 1)
        # Equality is retained even though a batch has room to remove it.
        assert retention.maintain_one(conn, settings, now)["pruned"] == 3
        assert counts(conn, target) == (4, 1)
        assert retention.checkpoint(conn, target).pruned_through_ms == 900000
    settings = Settings(
        sim_diagnostic_retention_days=8,
        sim_diagnostic_max_pairs=1,
        sim_diagnostic_maintenance_batch=2,
    )
    with clock_database.begin() as conn:
        outcome = retention.maintain_one(conn, settings, now + timedelta(seconds=61))
        assert (outcome["pruned"], outcome["over_cap_pairs"]) == (2, 1)
        assert counts(conn, target) == (2, 1)
    with clock_database.begin() as conn:
        outcome = retention.maintain_one(conn, settings, now + timedelta(seconds=62))
        assert (outcome["pruned"], outcome["over_cap_pairs"]) == (1, 0)
        assert counts(conn, target) == (1, 1)


@INTEGRATION
@pytest.mark.parametrize(
    "defect",
    [None, "legacy_deadline_gap", "ambiguous_legacy_event", "quarantined_occurrence"],
)
def test_legacy_backfill_preserves_history_and_blocks_unsafe_series(clock_database, defect):
    revision = import_module(REVISION)
    settings = Settings(sim_diagnostic_maintenance_batch=1)
    with clock_database.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        revision.downgrade()
        target = world(conn, tick=1)
        conn.execute(
            text("""UPDATE simulation.tasks SET completed_at=:now WHERE world_id=:world;
                    """),
            dict(now=BASE, world=target),
        )
        conn.execute(
            text("""INSERT INTO simulation.events
                      (world_id,task_key,simulation_ms,occurred_at,sample)
                    VALUES (:world,'periodic:300000',:due,:now,42)"""),
            dict(now=BASE, world=target, due=1 if defect == "ambiguous_legacy_event" else 300000),
        )
        origin = conn.scalar(
            text("SELECT id FROM simulation.events WHERE world_id=:world"), dict(world=target)
        )
        due = 900000 if defect == "legacy_deadline_gap" else 600000
        conn.execute(
            text("""INSERT INTO simulation.tasks
                      (world_id,task_key,due_ms,kind,repeat_ms,series_key,quarantined_at)
                    VALUES (:world,:key,:due,'sample',300000,'periodic:300000',:quarantine)"""),
            dict(
                world=target,
                key=f"periodic:{due}",
                due=due,
                quarantine=BASE if defect == "quarantined_occurrence" else None,
            ),
        )
        revision.upgrade()
        first = retention.maintain_one(conn, settings, BASE)
        second = retention.maintain_one(conn, settings, BASE + timedelta(seconds=1))
        state = retention.checkpoint(conn, target)
        assert state.blocked_reason == defect
        assert state.ready is (defect is None)
        assert (first.get("blocked_reason") or second.get("blocked_reason")) == defect
        assert (
            conn.scalar(
                text("SELECT id FROM simulation.events WHERE world_id=:world"), dict(world=target)
            )
            == origin
        )
        assert state.pruned_through_ms == 0
        if defect is None:
            assert counts(conn, target) == (1, 1)
            assert engine.advance_one(conn, reading(600), 1) == (target, 600_000_000, 1)
            assert retention.checkpoint(conn, target).completed_through_ms == 600000
        else:
            assert engine.advance_one(conn, reading(600), 32) == (target, 600_000_000, 0)
        # Backfill and blocked markers are reversible until a pair has been removed.
        revision.downgrade()


@INTEGRATION
def test_maintenance_skips_locked_world_and_blocks_corrupt_prefix(clock_database):
    with clock_database.begin() as conn:
        first, peer = sorted([world(conn), world(conn)])
        while engine.advance_one(conn, reading(600), 32):
            pass
    with clock_database.begin() as holder, clock_database.begin() as cleaner:
        holder.execute(text("SELECT id FROM worlds.worlds WHERE id=:id FOR UPDATE"), dict(id=first))
        outcome = retention.maintain_one(cleaner, Settings(sim_diagnostic_max_pairs=1), BASE)
        assert outcome["skipped_lock"] is True
        assert outcome["world_id"] == str(peer)
        assert outcome["pruned"] == 1
    with clock_database.begin() as conn:
        conn.execute(
            text("DELETE FROM simulation.events WHERE world_id=:world AND simulation_ms=300000"),
            dict(world=first),
        )
        outcome = retention.maintain_one(conn, Settings(sim_diagnostic_max_pairs=1), BASE)
        assert outcome["blocked_reason"] == "invalid_completed_prefix"
        assert retention.checkpoint(conn, first).pruned_through_ms == 0
        assert counts(conn, first) == (2, 1)


@INTEGRATION
def test_inline_prune_lock_rolls_back_completion_and_successor(clock_database, monkeypatch):
    monkeypatch.setattr(engine, "get_settings", lambda: Settings(sim_diagnostic_max_pairs=1))
    with clock_database.begin() as conn:
        target = world(conn, tick=1)
        assert engine.advance_one(conn, reading(300), 1) == (target, 300_000_000, 1)
    with clock_database.begin() as holder, clock_database.begin() as conn:
        holder.execute(
            text(
                "SELECT task_key FROM simulation.tasks WHERE world_id=:world AND due_ms=300000 "
                "FOR UPDATE"
            ),
            dict(world=target),
        )
        conn.exec_driver_sql("SET LOCAL lock_timeout='100ms'")
        assert engine.advance_one(conn, reading(600), 1) == (target, 300_000_000, 0)
        state = retention.checkpoint(conn, target)
        assert (state.completed_through_ms, state.pruned_through_ms) == (300000, 0)
        assert events(conn, target)[0].task_key == "periodic:300000"
        assert conn.execute(
            text("""SELECT due_ms,failures FROM simulation.tasks
                                     WHERE world_id=:world AND completed_at IS NULL"""),
            dict(world=target),
        ).one() == (600000, 0)
    with clock_database.begin() as conn:
        assert engine.advance_one(conn, reading(600), 1) == (target, 0, 1)
        assert engine.advance_one(conn, reading(600), 1) is None
        assert counts(conn, target) == (1, 1)
        assert events(conn, target)[0].task_key == "occurrence:15:periodic:300000:600000"


@INTEGRATION
def test_checkpoint_conflict_blocks_only_reserved_series(clock_database):
    with clock_database.begin() as conn:
        target = world(conn, tick=1)
        engine.enqueue_sample(conn, target, "protected", 310000)
        conn.execute(
            text("""INSERT INTO simulation.tasks (world_id,task_key,due_ms,kind)
                    VALUES (:world,'occurrence:15:periodic:300000:600000',1200000,'sample')"""),
            dict(world=target),
        )
        assert engine.advance_one(conn, reading(300), 32) == (target, 300_000_000, 0)
        assert retention.checkpoint(conn, target).blocked_reason == "successor_identity_conflict"
        assert counts(conn, target) == (0, 1)
        assert not events(conn, target)
        assert engine.advance_one(conn, reading(310), 32) == (target, 10_000_000, 1)
        assert not events(conn, target)


@INTEGRATION
@pytest.mark.parametrize(
    ("timeout_setting", "sqlstate"),
    [("lock_timeout", "55P03"), ("statement_timeout", "57014")],
)
def test_history_row_timeout_defers_only_that_world(clock_database, timeout_setting, sqlstate):
    with clock_database.begin() as conn:
        first, peer = sorted([world(conn), world(conn)])
        while engine.advance_one(conn, reading(600), 32):
            pass
    now = BASE + timedelta(days=8)
    settings = Settings(sim_diagnostic_maintenance_batch=1)
    with clock_database.begin() as holder:
        holder.execute(
            text("""SELECT task_key FROM simulation.tasks
                    WHERE world_id=:world AND due_ms=300000 FOR UPDATE"""),
            dict(world=first),
        )
        with clock_database.begin() as cleaner:
            cleaner.execute(
                text("SELECT set_config(:setting, '100ms', true)"),
                dict(setting=timeout_setting),
            )
            deferred = retention.maintain_one(cleaner, settings, now)
            assert deferred["world_id"] == str(first)
            assert deferred["retry_sqlstate"] == sqlstate
            assert deferred["retry_in_seconds"] == 5
            assert retention.checkpoint(cleaner, first).pruned_through_ms == 0
            assert counts(cleaner, first) == (2, 1)
            assert (
                cleaner.scalar(text("SELECT compacted FROM simulation.diagnostic_retention_guard"))
                is False
            )

        with clock_database.begin() as cleaner:
            assert retention.checkpoint(cleaner, first).next_cleanup_at == now + timedelta(
                seconds=5
            )
            result = retention.maintain_one(cleaner, settings, now + timedelta(seconds=1))
            assert result["world_id"] == str(peer)
            assert result["pruned"] == 1
        with clock_database.begin() as cleaner:
            result = retention.maintain_one(cleaner, settings, now + timedelta(seconds=2))
            assert result["world_id"] == str(peer)
            assert result["pruned"] == 1
            assert counts(cleaner, first) == (2, 1)
            assert counts(cleaner, peer) == (0, 1)

    with clock_database.begin() as cleaner:
        for second in (5, 6):
            result = retention.maintain_one(cleaner, settings, now + timedelta(seconds=second))
            assert result["world_id"] == str(first)
            assert result["pruned"] == 1
        assert counts(cleaner, first) == (0, 1)
        assert retention.checkpoint(cleaner, first).pruned_through_ms == 600000
        # The completed identity remains consumed after physical deletion.
        engine.enqueue_sample(cleaner, first, "periodic:300000", 300000, 300000)
        assert counts(cleaner, first) == (0, 1)
