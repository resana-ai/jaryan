"""The answer to an assistant's call is kept for a day, so that the same call is done once

Revision ID: 0008_tool_calls
Revises: 0007_refused_events
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_tool_calls"
down_revision: str | None = "0007_refused_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tool_calls",
        sa.Column("core_user_id", sa.String(255), primary_key=True),
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("answer", sa.JSON()),
        sa.Column("started_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_tool_calls_started_at", "tool_calls", ["started_at"])


def downgrade() -> None:
    op.drop_table("tool_calls")
