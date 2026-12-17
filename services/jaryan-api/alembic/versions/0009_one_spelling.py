"""The words of the stored jobs in the spelling the search uses now

Revision ID: 0009_one_spelling
Revises: 0008_tool_calls
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from jaryan_common.text import search_text

revision: str = "0009_one_spelling"
down_revision: str | None = "0008_tool_calls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

jobs = sa.table(
    "canonical_jobs",
    sa.column("id", sa.Uuid()),
    sa.column("title", sa.String()),
    sa.column("company", sa.String()),
    sa.column("location_city", sa.String()),
    sa.column("location", sa.String()),
    sa.column("description", sa.Text()),
    sa.column("skills", sa.JSON()),
    sa.column("search_text", sa.Text()),
)


def upgrade() -> None:
    bind = op.get_bind()
    c = jobs.c
    last = None
    while True:
        # a closed job whose text was taken out has no words, and gets none back
        page = sa.select(c.id, c.title, c.company, c.location_city, c.location, c.description, c.skills)
        page = page.where(c.search_text != "", *([c.id > last] if last else [])).order_by(c.id).limit(500)
        rows = bind.execute(page).all()
        if not rows:
            return
        for ident, title, company, city, location, description, skills in rows:
            text = search_text(title, company, city, location, *(skills or []), description)
            bind.execute(jobs.update().where(c.id == ident).values(search_text=text))
        last = rows[-1][0]


def downgrade() -> None:
    """The older search reads these words too."""
