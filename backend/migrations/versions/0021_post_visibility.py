"""social: visibilidade das publicações

Revision ID: 0021_post_visibility
Revises: 0020_activity_event_unique
Create Date: 2026-12-06 21:10:00.000000

Publicações de projeto passam a carregar a visibilidade no próprio registro,
para que continuem restritas mesmo depois que o quadro de origem for apagado.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021_post_visibility"
down_revision: str | Sequence[str] | None = "0020_activity_event_unique"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "posts",
        sa.Column(
            "visibility",
            sa.String(length=10),
            nullable=False,
            server_default=sa.text("'public'"),
        ),
    )
    op.execute("UPDATE posts SET visibility = 'project' WHERE project_id IS NOT NULL")


def downgrade() -> None:
    op.drop_column("posts", "visibility")
