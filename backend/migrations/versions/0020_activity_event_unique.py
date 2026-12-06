"""social: unicidade de eventos de atividade

Revision ID: 0020_activity_event_unique
Revises: 0019_comment_likes
Create Date: 2026-12-06 20:00:00.000000

Publicações automáticas são únicas por evento de origem: o índice parcial em
``(event_type, event_id)`` ignora as publicações manuais (``event_id`` nulo) e
serve de backstop para reprocessamentos concorrentes.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_activity_event_unique"
down_revision: str | Sequence[str] | None = "0019_comment_likes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "uq_posts_event_type_event_id",
        "posts",
        ["event_type", "event_id"],
        unique=True,
        postgresql_where=sa.text("event_id IS NOT NULL"),
        sqlite_where=sa.text("event_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_posts_event_type_event_id", table_name="posts")
