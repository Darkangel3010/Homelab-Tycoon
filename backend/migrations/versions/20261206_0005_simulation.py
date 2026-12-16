"""Persist authoritative clocks, scheduled tasks and simulation events."""

from alembic import op

revision = "20261206_0005"
down_revision = "20261206_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA simulation")
    op.execute("""
        CREATE TABLE simulation.clocks (
            world_id uuid PRIMARY KEY REFERENCES worlds.worlds(id) ON DELETE CASCADE,
            observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            next_tick_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            elapsed_ms bigint NOT NULL DEFAULT 0 CHECK (elapsed_ms >= 0),
            technology_ms bigint NOT NULL DEFAULT 0 CHECK (technology_ms >= 0),
            tick_count bigint NOT NULL DEFAULT 0 CHECK (tick_count >= 0),
            paused boolean NOT NULL DEFAULT false,
            speed integer NOT NULL DEFAULT 1 CHECK (speed BETWEEN 1 AND 100),
            tick_seconds integer NOT NULL DEFAULT 5 CHECK (tick_seconds BETWEEN 1 AND 300),
            start_year integer NOT NULL DEFAULT 2000 CHECK (start_year BETWEEN 1900 AND 2200),
            technology_year_seconds integer NOT NULL DEFAULT 1209600
                CHECK (technology_year_seconds BETWEEN 60 AND 31536000),
            seed bigint NOT NULL DEFAULT 0 CHECK (seed >= 0),
            version bigint NOT NULL DEFAULT 1 CHECK (version > 0)
        )
    """)
    op.execute("CREATE INDEX simulation_due ON simulation.clocks (next_tick_at, world_id) WHERE NOT paused")
    op.execute("""
        CREATE TABLE simulation.tasks (
            world_id uuid NOT NULL REFERENCES simulation.clocks(world_id) ON DELETE CASCADE,
            task_key text NOT NULL,
            due_ms bigint NOT NULL CHECK (due_ms >= 0),
            kind text NOT NULL CHECK (kind = 'sample'),
            repeat_ms bigint CHECK (repeat_ms > 0),
            completed_at timestamptz,
            PRIMARY KEY (world_id, task_key)
        )
    """)
    op.execute("""
        CREATE INDEX simulation_tasks_due ON simulation.tasks (world_id, due_ms, task_key)
        WHERE completed_at IS NULL
    """)
    op.execute("""
        CREATE TABLE simulation.events (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            world_id uuid NOT NULL,
            task_key text NOT NULL,
            simulation_ms bigint NOT NULL CHECK (simulation_ms >= 0),
            occurred_at timestamptz NOT NULL,
            sample integer NOT NULL CHECK (sample BETWEEN 0 AND 999999),
            UNIQUE (world_id, task_key),
            FOREIGN KEY (world_id, task_key) REFERENCES simulation.tasks(world_id, task_key)
                ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX simulation_events_recent ON simulation.events (world_id, occurred_at DESC, id DESC)")
    op.execute("""
        INSERT INTO simulation.clocks (world_id) SELECT id FROM worlds.worlds
    """)
    op.execute("""
        INSERT INTO simulation.tasks (world_id, task_key, due_ms, kind, repeat_ms)
        SELECT world_id, 'periodic:300000', 300000, 'sample', 300000 FROM simulation.clocks
    """)
    op.execute("""
        CREATE FUNCTION simulation.sync_world() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                INSERT INTO simulation.clocks (world_id) VALUES (NEW.id);
                INSERT INTO simulation.tasks (world_id, task_key, due_ms, kind, repeat_ms)
                VALUES (NEW.id, 'periodic:300000', 300000, 'sample', 300000);
            ELSIF NEW.active IS DISTINCT FROM OLD.active THEN
                UPDATE simulation.clocks SET observed_at=clock_timestamp(),
                    next_tick_at=clock_timestamp(), version=version+1 WHERE world_id=NEW.id;
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER simulation_sync_world AFTER INSERT OR UPDATE OF active ON worlds.worlds
        FOR EACH ROW EXECUTE FUNCTION simulation.sync_world()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER simulation_sync_world ON worlds.worlds")
    op.execute("DROP FUNCTION simulation.sync_world()")
    op.execute("DROP TABLE simulation.events")
    op.execute("DROP TABLE simulation.tasks")
    op.execute("DROP TABLE simulation.clocks")
    op.execute("DROP SCHEMA simulation")
