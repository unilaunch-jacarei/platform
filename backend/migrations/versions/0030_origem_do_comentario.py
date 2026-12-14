"""origem do comentário de tarefa: marca o texto criado por agente

Revision ID: 0030_origem_do_comentario
Revises: 0029_notificacoes_de_tarefa
Create Date: 2026-12-13 00:00:00.000000

O **Comentário de tarefa** ganha uma origem opcional, gravada pelo agente que
escreveu o texto. Comentário humano continua sem origem (``NULL``) e o downgrade
só remove a coluna, preservando o texto.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0030_origem_do_comentario"
down_revision: str | Sequence[str] | None = "0029_notificacoes_de_tarefa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("task_comments", sa.Column("source", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("task_comments", "source")
