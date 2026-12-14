"""última movimentação: instante da entrada na Coluna atual da Tarefa

Revision ID: 0032_ultima_movimentacao
Revises: 0030_origem_do_comentario
Create Date: 2026-12-14 00:00:00.000000

A **Tarefa** ganha o instante da **última movimentação**, definido na criação e
atualizado somente quando ela muda de **Coluna**. As tarefas existentes são
preenchidas com a data de atualização que já têm. O downgrade remove a coluna.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0032_ultima_movimentacao"
down_revision: str | Sequence[str] | None = "0030_origem_do_comentario"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("moved_at", sa.DateTime(timezone=True), nullable=True))
    op.execute(sa.text("UPDATE tasks SET moved_at = updated_at"))

    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("tasks") as batch:
            batch.alter_column(
                "moved_at",
                existing_type=sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
            )
        return

    op.alter_column(
        "tasks",
        "moved_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("CURRENT_TIMESTAMP"),
    )


def downgrade() -> None:
    op.drop_column("tasks", "moved_at")
