"""Preserve opaque identifiers for platform invitations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261206_0003"
down_revision = "20261206_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "invitations",
        sa.Column("id", postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        schema="identity",
    )
    op.add_column("invitations", sa.Column("redeemed_at", sa.DateTime(timezone=True)), schema="identity")
    op.create_unique_constraint("invitations_id_key", "invitations", ["id"], schema="identity")


def downgrade() -> None:
    op.execute("DELETE FROM identity.invitations WHERE redeemed_at IS NOT NULL")
    op.drop_column("invitations", "redeemed_at", schema="identity")
    op.drop_constraint("invitations_id_key", "invitations", schema="identity", type_="unique")
    op.drop_column("invitations", "id", schema="identity")
