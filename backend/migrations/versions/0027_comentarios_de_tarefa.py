"""comentários de tarefa: tabela, resposta de um nível e ordem de leitura

Revision ID: 0027_comentarios_de_tarefa
Revises: 0026_imagens_de_perfil
Create Date: 2026-12-13 00:00:00.000000

O **Comentário de tarefa** guarda markdown cru e pertence a uma Tarefa e a um
Autor, com um ``parent_id`` opcional que a **Resposta de tarefa** usa para
vincular ao comentário de topo. ``edited_at`` só é preenchido na edição, para a
interface distinguir comentário editado. A exclusão da Tarefa ou do Autor apaga
os comentários (``CASCADE``), e a exclusão de um comentário de topo apaga as
respostas no mesmo caminho. O índice ``(task_id, created_at)`` serve à listagem
cronológica do drawer.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0027_comentarios_de_tarefa"
down_revision: str | Sequence[str] | None = "0026_imagens_de_perfil"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "task_comments",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("task_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("author_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("parent_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("edited_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["task_comments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_task_comments_author_id", "task_comments", ["author_id"])
    op.create_index("ix_task_comments_parent_id", "task_comments", ["parent_id"])
    op.create_index(
        "ix_task_comments_task_created",
        "task_comments",
        ["task_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_task_comments_task_created", table_name="task_comments")
    op.drop_index("ix_task_comments_parent_id", table_name="task_comments")
    op.drop_index("ix_task_comments_author_id", table_name="task_comments")
    op.drop_table("task_comments")
