"""Journal independently committed publisher observations."""

from alembic import op

revision = "20261207_0008"
down_revision = "20261206_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE simulation.publishers (
            id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            sampled_us bigint NOT NULL CHECK (sampled_us >= 0),
            coverage int8multirange NOT NULL DEFAULT '{}'
        )
    """)


def downgrade() -> None:
    # Operators stop writers and reconcile the last observations first.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM simulation.publishers) THEN
                RAISE EXCEPTION 'Reconcile pending publisher evidence before downgrade';
            END IF;
        END $$;
    """)
    op.execute("DROP TABLE simulation.publishers")
