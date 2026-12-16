"""Meetings of Vaght and practice sessions of Sohbat, for people who asked to see them

Revision ID: 0003_outside_facts
Revises: 0002_shared_pipeline
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_outside_facts"
down_revision: str | None = "0002_shared_pipeline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "outside_facts",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tracker_item_id", UUID, sa.ForeignKey("tracker_items.id", ondelete="SET NULL")),
        sa.Column("product", sa.String(20), nullable=False),
        sa.Column("ref_id", sa.String(80), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("starts_at", sa.DateTime()),
        sa.Column("minutes", sa.Integer()),
        sa.Column("happened_at", sa.DateTime(), nullable=False),
        sa.Column("received_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "product", "ref_id", name="uq_outside_fact"),
    )
    op.create_index("ix_outside_facts_user_id", "outside_facts", ["user_id"])
    op.create_index("ix_outside_facts_tracker_item_id", "outside_facts", ["tracker_item_id"])


def downgrade() -> None:
    op.drop_table("outside_facts")
