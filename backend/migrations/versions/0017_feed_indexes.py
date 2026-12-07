"""social: índices da timeline do feed por tipo e projeto

Revision ID: 0017_feed_indexes
Revises: 0016_social_feed
Create Date: 2026-12-05 16:10:00.000000

Índices compostos para as consultas da timeline: feed filtrado por tipo e feed
de um projeto, ambos ordenados pela data de criação. A timeline global já usa
``ix_posts_created_at``, criado em ``0016_social_feed``.
"""

from typing import Sequence

from alembic import op

revision: str = "0017_feed_indexes"
down_revision: str | Sequence[str] | None = "0016_social_feed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_posts_post_type_created_at",
        "posts",
        ["post_type", "created_at"],
    )
    op.create_index(
        "ix_posts_project_id_created_at",
        "posts",
        ["project_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_posts_project_id_created_at", table_name="posts")
    op.drop_index("ix_posts_post_type_created_at", table_name="posts")
