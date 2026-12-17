"""Files on a card, searches a person keeps, and offers on their way to Separ

Revision ID: 0005_files_and_searches
Revises: 0004_own_pipeline
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_files_and_searches"
down_revision: str | None = "0004_own_pipeline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
UID = postgresql.UUID(as_uuid=True)


def _link(name: str, target: str) -> Any:
    return sa.Column(name, UID, sa.ForeignKey(target, ondelete="CASCADE"), nullable=False, index=True)


def _owned(name: str, *columns: Any) -> None:
    op.create_table(
        name,
        sa.Column("id", UID, primary_key=True),
        _link("user_id", "users.id"),
        *columns,
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )


def upgrade() -> None:
    _owned(
        "card_files",
        _link("tracker_item_id", "tracker_items.id"),
        sa.Column("core_file_id", sa.String(80), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
    )
    _owned(
        "saved_searches",
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("query", sa.String(200)),
        sa.Column("filters", sa.JSON(), nullable=False),
        sa.UniqueConstraint("user_id", "name", name="uq_saved_search_name"),
    )
    _owned(
        "offer_handovers",
        _link("tracker_item_id", "tracker_items.id"),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("offer_handovers")
    op.drop_table("saved_searches")
    op.drop_table("card_files")
