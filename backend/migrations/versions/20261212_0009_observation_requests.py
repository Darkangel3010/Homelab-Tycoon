"""Fence remote clock controls with source-acknowledged observation requests."""

from alembic import op

revision = "20261212_0009"
down_revision = "20261207_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE simulation.observation_requests AS bigint CACHE 1 NO CYCLE")
    op.execute("""ALTER TABLE simulation.publishers ADD COLUMN observation_request
                  bigint NOT NULL DEFAULT 0 CHECK (observation_request >= 0)""")


def downgrade() -> None:
    # Stop writers before changing protocol. Acknowledgements are transient;
    # all interval evidence and the applied clock remain in the 0008 schema.
    op.execute("ALTER TABLE simulation.publishers DROP COLUMN observation_request")
    op.execute("DROP SEQUENCE simulation.observation_requests")
