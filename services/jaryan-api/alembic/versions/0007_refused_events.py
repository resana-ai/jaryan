"""What was refused for good is set aside where it can be seen

Revision ID: 0007_refused_events
Revises: 0006_follow_ups_and_feed
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_refused_events"
down_revision: str | None = "0006_follow_ups_and_feed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("outbox_events", sa.Column("set_aside_at", sa.DateTime()))
    op.add_column("processed_events", sa.Column("last_error", sa.String(500)))


def downgrade() -> None:
    op.drop_column("processed_events", "last_error")
    op.drop_column("outbox_events", "set_aside_at")
