"""menções de tarefa: relação própria entre Comentário de tarefa e membro do Quadro

Revision ID: 0028_mencoes_de_tarefa
Revises: 0027_comentarios_de_tarefa
Create Date: 2026-12-13 00:00:00.000000

As **Menções** resolvidas no servidor ficam registradas nesta relação, uma linha
por par comentário/pessoa, sem alterar o markdown cru do comentário. A chave
única impede a mesma pessoa duas vezes no mesmo comentário, e a exclusão do
comentário ou da conta remove os vínculos em ``CASCADE``.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0028_mencoes_de_tarefa"
down_revision: str | Sequence[str] | None = "0027_comentarios_de_tarefa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "task_comment_mentions",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("comment_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["comment_id"], ["task_comments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("comment_id", "user_id", name="uq_task_comment_mentions_comment_user"),
    )
    op.create_index("ix_task_comment_mentions_comment_id", "task_comment_mentions", ["comment_id"])
    op.create_index("ix_task_comment_mentions_user_id", "task_comment_mentions", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_task_comment_mentions_user_id", table_name="task_comment_mentions")
    op.drop_index("ix_task_comment_mentions_comment_id", table_name="task_comment_mentions")
    op.drop_table("task_comment_mentions")
