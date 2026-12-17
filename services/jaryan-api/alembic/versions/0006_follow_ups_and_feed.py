"""Not for me, follow-ups that were said, and the secret address of a calendar

Revision ID: 0006_follow_ups_and_feed
Revises: 0005_files_and_searches
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_follow_ups_and_feed"
down_revision: str | None = "0005_files_and_searches"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
UID = postgresql.UUID(as_uuid=True)


def _link(name: str, target: str, *, unique: bool = False) -> Any:
    return sa.Column(
        name, UID, sa.ForeignKey(target, ondelete="CASCADE"), nullable=False, index=not unique, unique=unique
    )


def _table(name: str, *columns: Any) -> None:
    made = sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False)
    op.create_table(name, sa.Column("id", UID, primary_key=True), *columns, made)


def upgrade() -> None:
    op.create_index("ix_tracker_activities_user_id", "tracker_activities", ["user_id"])
    _table(
        "dismissed_jobs",
        _link("user_id", "users.id"),
        _link("job_id", "canonical_jobs.id"),
        sa.Column("reason", sa.String(20)),
        sa.UniqueConstraint("user_id", "job_id", name="uq_dismissed_job"),
    )
    _table(
        "follow_ups",
        _link("user_id", "users.id"),
        _link("tracker_item_id", "tracker_items.id"),
        sa.Column("reason", sa.String(20), nullable=False),
        sa.Column("due_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("tracker_item_id", "reason", "due_at", name="uq_follow_up"),
    )
    op.create_table(
        "rate_counts",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("until", sa.DateTime(), nullable=False, index=True),
        sa.Column("count", sa.Integer(), nullable=False),
    )
    _table(
        "hidden_advice",
        _link("user_id", "users.id"),
        sa.Column("key", sa.String(120), nullable=False),
        sa.UniqueConstraint("user_id", "key", name="uq_hidden_advice"),
    )
    _table(
        "calendar_feeds",
        _link("user_id", "users.id", unique=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("locale", sa.String(5), server_default="fa", nullable=False),
    )


def downgrade() -> None:
    op.drop_table("calendar_feeds")
    op.drop_table("rate_counts")
    op.drop_table("hidden_advice")
    op.drop_table("follow_ups")
    op.drop_table("dismissed_jobs")
    op.drop_index("ix_tracker_activities_user_id", "tracker_activities")
