"""usuarios: presença própria (online, focado ou invisível)

Revision ID: 0016_presenca
Revises: 0015_conexoes
Create Date: 2026-12-21 17:00:00.000000

O estado escolhido pela pessoa para a sua Presença fica no próprio usuário;
a atividade ao vivo (Ponto ativo + rota) é derivada de dados reais no
frontend. Usuários existentes nascem ``online``.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_presenca"
down_revision: str | Sequence[str] | None = "0015_conexoes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("usuarios") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "presenca",
                    sa.String(length=20),
                    nullable=False,
                    server_default="online",
                )
            )
            batch_op.create_check_constraint(
                "ck_usuarios_presenca",
                "presenca IN ('online', 'focado', 'invisivel')",
            )
    else:
        op.add_column(
            "usuarios",
            sa.Column(
                "presenca",
                sa.String(length=20),
                nullable=False,
                server_default="online",
            ),
        )
        op.create_check_constraint(
            "ck_usuarios_presenca",
            "usuarios",
            "presenca IN ('online', 'focado', 'invisivel')",
        )


def downgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("usuarios") as batch_op:
            batch_op.drop_constraint("ck_usuarios_presenca", type_="check")
            batch_op.drop_column("presenca")
    else:
        op.drop_constraint("ck_usuarios_presenca", "usuarios", type_="check")
        op.drop_column("usuarios", "presenca")
