"""Add bounded diagnostic history checkpoints without rewriting old history."""

from alembic import op

revision = "20261216_0010"
down_revision = "20261212_0009"
branch_labels = None
depends_on = None


def sync_world(with_retention: bool) -> None:
    marker_column = ", diagnostic_version" if with_retention else ""
    marker_value = ", 1" if with_retention else ""
    initialize = (
        "INSERT INTO simulation.diagnostic_series (world_id, version, ready) VALUES (NEW.id, 1, true);"
        if with_retention
        else ""
    )
    op.execute(f"""
        CREATE OR REPLACE FUNCTION simulation.sync_world() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                INSERT INTO simulation.clocks (world_id, operational_us, next_tick_us)
                VALUES (NEW.id, (SELECT operational_us FROM simulation.continuity),
                        (SELECT operational_us FROM simulation.continuity));
                {initialize}
                INSERT INTO simulation.tasks (world_id, task_key, due_ms, kind, repeat_ms,
                                              series_key{marker_column})
                VALUES (NEW.id, 'periodic:300000', 300000, 'sample', 300000,
                        'periodic:300000'{marker_value});
            ELSIF NEW.active IS DISTINCT FROM OLD.active THEN
                UPDATE simulation.clocks SET observed_at=clock_timestamp(),
                    next_tick_at=clock_timestamp(), version=version+1,
                    operational_us=(SELECT operational_us FROM simulation.continuity),
                    next_tick_us=(SELECT operational_us FROM simulation.continuity)
                WHERE world_id=NEW.id;
            END IF;
            RETURN NEW;
        END;
        $$
    """)


def upgrade() -> None:
    op.execute("""
        ALTER TABLE simulation.tasks ADD COLUMN diagnostic_version smallint,
        ADD CONSTRAINT diagnostic_task_identity CHECK (
            diagnostic_version IS NULL OR (
                diagnostic_version = 1 AND kind = 'sample'
                AND series_key IS NOT DISTINCT FROM 'periodic:300000'
                AND repeat_ms IS NOT DISTINCT FROM 300000
                AND due_ms > 0 AND due_ms % 300000 = 0
            )
        )
    """)
    op.execute("""
        CREATE TABLE simulation.diagnostic_series (
            world_id uuid NOT NULL REFERENCES simulation.clocks(world_id) ON DELETE CASCADE,
            version smallint NOT NULL CHECK (version = 1),
            ready boolean NOT NULL DEFAULT false,
            completed_through_ms bigint NOT NULL DEFAULT 0
                CHECK (completed_through_ms >= 0 AND completed_through_ms % 300000 = 0),
            pruned_through_ms bigint NOT NULL DEFAULT 0 CHECK (
                pruned_through_ms >= 0 AND pruned_through_ms <= completed_through_ms
                AND pruned_through_ms % 300000 = 0
                AND (ready OR pruned_through_ms = 0)
            ),
            blocked_reason text,
            next_cleanup_at timestamptz NOT NULL DEFAULT 'epoch',
            PRIMARY KEY (world_id, version)
        )
    """)
    op.execute("""
        CREATE INDEX diagnostic_cleanup_due ON simulation.diagnostic_series
            (next_cleanup_at, world_id, version) WHERE blocked_reason IS NULL
    """)
    op.execute("""
        CREATE TABLE simulation.diagnostic_retention_guard (
            singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
            compacted boolean NOT NULL DEFAULT false
        )
    """)
    op.execute("INSERT INTO simulation.diagnostic_retention_guard DEFAULT VALUES")
    # O(worlds) metadata only. The worker classifies task history in bounded transactions.
    op.execute("""
        INSERT INTO simulation.diagnostic_series (world_id, version)
        SELECT world_id, 1 FROM simulation.clocks
    """)
    op.execute("""
        CREATE VIEW simulation.dispatchable_tasks AS
        SELECT t.* FROM simulation.tasks t
        WHERE t.completed_at IS NULL AND t.quarantined_at IS NULL AND (
            t.series_key IS DISTINCT FROM 'periodic:300000' OR EXISTS (
                SELECT 1 FROM simulation.diagnostic_series d
                WHERE d.world_id=t.world_id AND d.version=1 AND d.ready
                AND d.blocked_reason IS NULL AND t.diagnostic_version=d.version
            )
        )
    """)
    sync_world(with_retention=True)


def downgrade() -> None:
    # Operators stop writers before the downgrade. The locks also fence a prune in flight.
    op.execute("LOCK simulation.tasks IN ACCESS EXCLUSIVE MODE")
    op.execute("LOCK simulation.diagnostic_retention_guard IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM simulation.diagnostic_retention_guard WHERE compacted) THEN
                RAISE EXCEPTION 'Cannot downgrade after diagnostic compaction. Restore a backup.';
            END IF;
        END $$;
    """)
    sync_world(with_retention=False)
    op.execute("DROP VIEW simulation.dispatchable_tasks")
    op.execute("DROP TABLE simulation.diagnostic_series, simulation.diagnostic_retention_guard")
    op.execute("ALTER TABLE simulation.tasks DROP COLUMN diagnostic_version")
