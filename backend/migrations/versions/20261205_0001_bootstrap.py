"""Create bootstrap metadata table.

Revision ID: 20261205_0001
Revises:
Create Date: 2026-12-05
"""

from alembic import op
import sqlalchemy as sa

revision = "20261205_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "schema_metadata",
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("value", sa.String(length=256), nullable=False),
        sa.PrimaryKeyConstraint("key"),
        schema="public",
    )
    op.execute("INSERT INTO schema_metadata (key, value) VALUES ('bootstrap', '2026-12-05')")


def downgrade() -> None:
    op.drop_table("schema_metadata", schema="public")

