"""A board that each person arranges: lanes, colours and fields of their own

Revision ID: 0004_own_pipeline
Revises: 0003_outside_facts
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_own_pipeline"
down_revision: str | None = "0003_outside_facts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pipelines",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("lanes", sa.JSON(), nullable=False),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.add_column("tracker_items", sa.Column("lane", sa.String(20)))
    op.add_column("tracker_items", sa.Column("extra", sa.JSON()))


def downgrade() -> None:
    op.drop_column("tracker_items", "extra")
    op.drop_column("tracker_items", "lane")
    op.drop_table("pipelines")
