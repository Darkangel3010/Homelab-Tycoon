"""Persist exact prospective technology pace changes and audit values."""

from alembic import op

revision = "20261206_0007"
down_revision = "20261206_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A zero anchor applies the existing pace to the entire legacy counter, including its
    # sub-millisecond remainder, until a prospective pace change establishes a new anchor.
    op.execute("""
        ALTER TABLE simulation.clocks
            ADD COLUMN technology_base_num numeric NOT NULL DEFAULT 0
                CHECK (technology_base_num >= 0 AND scale(technology_base_num) = 0),
            ADD COLUMN technology_base_den numeric NOT NULL DEFAULT 1
                CHECK (technology_base_den > 0 AND scale(technology_base_den) = 0),
            ADD COLUMN technology_anchor_us numeric NOT NULL DEFAULT 0
                CHECK (technology_anchor_us >= 0 AND scale(technology_anchor_us) = 0
                    AND technology_anchor_us <=
                        technology_ms::numeric * 1000 + technology_remainder_us),
            ADD COLUMN technology_release_floor bigint
    """)
    op.execute("""
        ALTER TABLE audit.events ADD COLUMN previous_technology_year_seconds integer,
            ADD COLUMN new_technology_year_seconds integer,
            ADD CONSTRAINT technology_pace_audit_values CHECK (
                (action = 'world.technology_pace_changed'
                    AND previous_technology_year_seconds IS NOT NULL
                    AND new_technology_year_seconds IS NOT NULL
                    AND previous_technology_year_seconds BETWEEN 60 AND 31536000
                    AND new_technology_year_seconds BETWEEN 60 AND 31536000
                    AND previous_technology_year_seconds <> new_technology_year_seconds)
                OR (action <> 'world.technology_pace_changed'
                    AND previous_technology_year_seconds IS NULL
                    AND new_technology_year_seconds IS NULL))
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (
                SELECT 1 FROM simulation.clocks
                WHERE technology_base_num * technology_year_seconds::numeric * 1000000
                      <> technology_anchor_us * technology_base_den
                    OR technology_release_floor >
                        start_year + technology_ms / (1000::bigint * technology_year_seconds)
            ) OR EXISTS (
                SELECT 1 FROM audit.events WHERE action = 'world.technology_pace_changed'
            ) THEN
                RAISE EXCEPTION 'Cannot downgrade without losing technology progression or pace audit history';
            END IF;
        END $$;
    """)
    op.execute("""
        ALTER TABLE audit.events DROP CONSTRAINT technology_pace_audit_values,
            DROP COLUMN previous_technology_year_seconds, DROP COLUMN new_technology_year_seconds
    """)
    op.execute("""
        ALTER TABLE simulation.clocks DROP COLUMN technology_base_num,
            DROP COLUMN technology_base_den, DROP COLUMN technology_anchor_us,
            DROP COLUMN technology_release_floor
    """)
