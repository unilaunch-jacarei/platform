"""notificações de tarefa: referência à Tarefa e tipos de comentário, resposta e menção

Revision ID: 0029_notificacoes_de_tarefa
Revises: 0028_mencoes_de_tarefa
Create Date: 2026-12-13 00:00:00.000000

As **Notificações de Tarefa** passam a guardar a **Tarefa** de origem em
``task_id``, que sobrevive à exclusão do alvo (``SET NULL``) para esconder o
item sem perder o histórico. Os tipos ``task_comment``, ``task_reply`` e
``task_mention`` entram na restrição de ``type`` e no grupo **Tarefas** das
preferências. As notificações existentes de atribuição e conclusão recebem a
Tarefa a partir de ``event_id``, para a leitura recalcular a visibilidade e
abrir o drawer. No SQLite a restrição de ``type`` muda com a recriação da
tabela, porque a alteração de ``CHECK`` exige isso. O downgrade remove as
notificações dos tipos que ainda não existiam, porque a revisão anterior não as
aceita.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0029_notificacoes_de_tarefa"
down_revision: str | Sequence[str] | None = "0028_mencoes_de_tarefa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIPOS_ANTIGOS = "'badge', 'comment', 'reply', 'like', 'task_assigned', 'task_completed'"
TIPOS_NOVOS = (
    "'badge', 'comment', 'reply', 'like', 'task_assigned', 'task_completed', "
    "'task_comment', 'task_reply', 'task_mention'"
)


def upgrade() -> None:
    sqlite = op.get_bind().dialect.name == "sqlite"
    coluna = sa.Column("task_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True)

    if sqlite:
        with op.batch_alter_table("notificacoes", recreate="always") as batch:
            batch.add_column(coluna)
            batch.create_foreign_key(
                "fk_notificacoes_task_id_tasks", "tasks", ["task_id"], ["id"], ondelete="SET NULL"
            )
            batch.drop_constraint("ck_notificacoes_type", type_="check")
            batch.create_check_constraint("ck_notificacoes_type", f"type IN ({TIPOS_NOVOS})")
    else:
        op.add_column("notificacoes", coluna)
        op.create_foreign_key(
            "fk_notificacoes_task_id_tasks",
            "notificacoes",
            "tasks",
            ["task_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.drop_constraint("ck_notificacoes_type", "notificacoes", type_="check")
        op.create_check_constraint(
            "ck_notificacoes_type", "notificacoes", f"type IN ({TIPOS_NOVOS})"
        )

    op.create_index("ix_notificacoes_task_id", "notificacoes", ["task_id"])

    op.execute(
        """
        UPDATE notificacoes
        SET task_id = event_id
        WHERE type IN ('task_assigned', 'task_completed')
          AND event_type = 'task'
          AND task_id IS NULL
          AND event_id IN (SELECT id FROM tasks)
        """
    )


def downgrade() -> None:
    # Os tipos novos não existem na revisão anterior, então saem junto.
    op.execute(
        "DELETE FROM notificacoes WHERE type IN ('task_comment', 'task_reply', 'task_mention')"
    )
    op.execute("UPDATE notificacoes SET task_id = NULL")
    op.drop_index("ix_notificacoes_task_id", table_name="notificacoes")

    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("notificacoes", recreate="always") as batch:
            batch.drop_constraint("ck_notificacoes_type", type_="check")
            batch.create_check_constraint("ck_notificacoes_type", f"type IN ({TIPOS_ANTIGOS})")
            batch.drop_column("task_id")
    else:
        op.drop_constraint("fk_notificacoes_task_id_tasks", "notificacoes", type_="foreignkey")
        op.drop_column("notificacoes", "task_id")
        op.drop_constraint("ck_notificacoes_type", "notificacoes", type_="check")
        op.create_check_constraint(
            "ck_notificacoes_type", "notificacoes", f"type IN ({TIPOS_ANTIGOS})"
        )
