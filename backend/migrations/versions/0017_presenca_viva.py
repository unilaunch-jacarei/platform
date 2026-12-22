"""usuarios: metadados leves de presença ao vivo

Revision ID: 0017_presenca_viva
Revises: 0016_presenca
Create Date: 2026-12-21 19:20:00.000000

Adiciona ``presenca_atividade``, ``presenca_projeto_id`` e ``presenca_visto_em``
em ``usuarios`` para suportar heartbeat autenticado e Presença ao vivo de
terceiros (TTL de 5 minutos, priorizando Ponto ativo e ocultando tudo quando
``presenca = 'invisivel'``).
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0017_presenca_viva"
down_revision: str | Sequence[str] | None = "0016_presenca"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("usuarios") as batch_op:
            batch_op.add_column(
                sa.Column("presenca_atividade", sa.String(length=255), nullable=True)
            )
            batch_op.add_column(
                sa.Column(
                    "presenca_projeto_id",
                    fastapi_users_db_sqlalchemy.generics.GUID(),
                    nullable=True,
                )
            )
            batch_op.add_column(
                sa.Column("presenca_visto_em", sa.DateTime(timezone=True), nullable=True)
            )
    else:
        op.add_column(
            "usuarios", sa.Column("presenca_atividade", sa.String(length=255), nullable=True)
        )
        op.add_column(
            "usuarios",
            sa.Column(
                "presenca_projeto_id",
                fastapi_users_db_sqlalchemy.generics.GUID(),
                nullable=True,
            ),
        )
        op.add_column(
            "usuarios",
            sa.Column("presenca_visto_em", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("usuarios") as batch_op:
            batch_op.drop_column("presenca_visto_em")
            batch_op.drop_column("presenca_projeto_id")
            batch_op.drop_column("presenca_atividade")
    else:
        op.drop_column("usuarios", "presenca_visto_em")
        op.drop_column("usuarios", "presenca_projeto_id")
        op.drop_column("usuarios", "presenca_atividade")
