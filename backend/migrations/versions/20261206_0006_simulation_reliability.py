"""Preserve clock precision and isolate scheduled occurrence failures."""

from alembic import op

revision = "20261206_0006"
down_revision = "20261206_0005"
branch_labels = None
depends_on = None

SYNC = """
CREATE OR REPLACE FUNCTION simulation.sync_world() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO simulation.clocks (world_id{clock_columns})
        VALUES (NEW.id{clock_values});
        INSERT INTO simulation.tasks (world_id, task_key, due_ms, kind, repeat_ms{task_columns})
        VALUES (NEW.id, 'periodic:300000', 300000, 'sample', 300000{task_values});
    ELSIF NEW.active IS DISTINCT FROM OLD.active THEN
        UPDATE simulation.clocks SET observed_at=clock_timestamp(),
            next_tick_at=clock_timestamp(), version=version+1{activation} WHERE world_id=NEW.id;
    END IF;
    RETURN NEW;
END;
$$
"""


def upgrade() -> None:
    op.execute("""
        CREATE TABLE simulation.continuity (
            singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
            operational_us bigint NOT NULL DEFAULT 0,
            boot_id text,
            monotonic_us bigint NOT NULL DEFAULT 0,
            worker_us bigint NOT NULL DEFAULT 0,
            wall_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            database_started timestamptz NOT NULL DEFAULT pg_postmaster_start_time()
        )
    """)
    op.execute("INSERT INTO simulation.continuity DEFAULT VALUES")
    op.execute("""
        ALTER TABLE simulation.clocks ADD COLUMN operational_us bigint NOT NULL DEFAULT 0,
            ADD COLUMN next_tick_us bigint NOT NULL DEFAULT 0,
            ADD COLUMN elapsed_remainder_us integer NOT NULL DEFAULT 0,
            ADD COLUMN technology_remainder_us integer NOT NULL DEFAULT 0,
            ADD COLUMN last_dispatched bigint NOT NULL DEFAULT 0,
            ADD COLUMN backlog_since_us bigint
    """)
    op.execute("CREATE SEQUENCE simulation.dispatch_order")
    op.execute(
        "CREATE INDEX simulation_logical_due ON simulation.clocks (next_tick_us) WHERE NOT paused"
    )
    op.execute("""
        ALTER TABLE simulation.tasks ADD COLUMN series_key text,
            ADD COLUMN failures integer NOT NULL DEFAULT 0,
            ADD COLUMN retry_at_us bigint NOT NULL DEFAULT 0,
            ADD COLUMN quarantined_at timestamptz
    """)
    op.execute("""
        UPDATE simulation.tasks SET series_key='periodic:300000'
        WHERE repeat_ms=300000 AND task_key='periodic:' || due_ms::text AND due_ms>=300000
                AND due_ms % 300000=0
    """)
    op.execute("""
        UPDATE simulation.tasks SET series_key=task_key
        WHERE repeat_ms IS NOT NULL AND series_key IS NULL
    """)
    op.execute("""
        CREATE UNIQUE INDEX simulation_series_occurrences ON simulation.tasks
            (world_id, series_key, due_ms) WHERE series_key IS NOT NULL
    """)
    op.execute("DROP INDEX simulation.simulation_tasks_due")
    op.execute("""
        CREATE INDEX simulation_tasks_due ON simulation.tasks (world_id, due_ms, task_key)
        WHERE completed_at IS NULL AND quarantined_at IS NULL
    """)
    op.execute(
        SYNC.format(
            clock_columns=", operational_us, next_tick_us",
            clock_values=", (SELECT operational_us FROM simulation.continuity), "
            "(SELECT operational_us FROM simulation.continuity)",
            task_columns=", series_key",
            task_values=", 'periodic:300000'",
            activation=", operational_us=(SELECT operational_us FROM simulation.continuity), "
            "next_tick_us=(SELECT operational_us FROM simulation.continuity)",
        )
    )


def downgrade() -> None:
    op.execute(
        SYNC.format(
            clock_columns="", clock_values="", task_columns="", task_values="", activation=""
        )
    )
    op.execute("DROP INDEX simulation.simulation_logical_due")
    op.execute("DROP INDEX simulation.simulation_series_occurrences")
    op.execute("DROP INDEX simulation.simulation_tasks_due")
    op.execute("""
        CREATE INDEX simulation_tasks_due ON simulation.tasks (world_id, due_ms, task_key)
        WHERE completed_at IS NULL
    """)
    # Keep terminal failures out of the legacy runnable queue.
    op.execute(
        "UPDATE simulation.tasks SET completed_at=quarantined_at WHERE quarantined_at IS NOT NULL"
    )
    op.execute("""
        ALTER TABLE simulation.tasks DROP COLUMN series_key, DROP COLUMN failures,
            DROP COLUMN retry_at_us, DROP COLUMN quarantined_at
    """)
    op.execute("""
        ALTER TABLE simulation.clocks DROP COLUMN operational_us, DROP COLUMN next_tick_us,
            DROP COLUMN elapsed_remainder_us, DROP COLUMN technology_remainder_us,
            DROP COLUMN last_dispatched, DROP COLUMN backlog_since_us
    """)
    op.execute("DROP SEQUENCE simulation.dispatch_order")
    op.execute("DROP TABLE simulation.continuity")
