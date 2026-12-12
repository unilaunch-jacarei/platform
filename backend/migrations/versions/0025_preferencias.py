"""configurações: preferências por usuário

Revision ID: 0025_preferencias
Revises: 0022_dashboard_indicators
Create Date: 2026-12-12 00:00:00.000000

As preferências de Configurações ficam em uma tabela própria, em relação um
para um com a conta. A ausência da linha significa preferências padrão, então
não há backfill: quem nunca alterou nada continua lendo os valores padrão.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0025_preferencias"
down_revision: str | Sequence[str] | None = "0022_dashboard_indicators"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "usuario_preferencias",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("tema", sa.String(length=10), server_default="dark", nullable=False),
        sa.Column("notificar_interacoes", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("notificar_badges", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("notificar_tarefas", sa.Boolean(), server_default=sa.true(), nullable=False),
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
        sa.CheckConstraint(
            "tema IN ('light', 'dark', 'system')",
            name="ck_usuario_preferencias_tema",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_usuario_preferencias_user_id"),
    )


def downgrade() -> None:
    op.drop_table("usuario_preferencias")
