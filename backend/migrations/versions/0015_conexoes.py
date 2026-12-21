"""conexões: grafo social assimétrico (seguir)

Revision ID: 0015_conexoes
Revises: 0014_contratacao
Create Date: 2026-12-21 16:00:00.000000

A tabela ``conexoes`` guarda o vínculo assimétrico ``seguidor`` → ``seguido``
(qualquer membro segue outro sem aprovação). Colegas de Projeto são conexões
naturais derivadas da lista de membros — não geram linha aqui.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0015_conexoes"
down_revision: str | Sequence[str] | None = "0014_contratacao"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "conexoes",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("seguidor_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("seguido_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint("seguidor_id <> seguido_id", name="ck_conexoes_nao_auto_seguir"),
        sa.ForeignKeyConstraint(["seguidor_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["seguido_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("seguidor_id", "seguido_id", name="uq_conexoes_seguidor_seguido"),
    )
    op.create_index(op.f("ix_conexoes_seguidor_id"), "conexoes", ["seguidor_id"], unique=False)
    op.create_index(op.f("ix_conexoes_seguido_id"), "conexoes", ["seguido_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_conexoes_seguido_id"), table_name="conexoes")
    op.drop_index(op.f("ix_conexoes_seguidor_id"), table_name="conexoes")
    op.drop_table("conexoes")
