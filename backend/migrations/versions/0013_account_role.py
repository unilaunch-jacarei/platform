"""usuarios: papel de conta (desenvolvedor, cliente ou gerente)

Revision ID: 0013_account_role
Revises: 0012_time_entries
Create Date: 2026-12-21 14:00:00.000000

O papel de conta governa o que o participante faz na plataforma como um todo e
coexiste com o papel por Projeto (``board_members.role``). Usuários já existentes
nascem como ``desenvolvedor``; o default também vale para cadastros sem o campo.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_account_role"
down_revision: str | Sequence[str] | None = "0012_time_entries"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("usuarios") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "papel_conta",
                    sa.String(length=20),
                    nullable=False,
                    server_default="desenvolvedor",
                )
            )
            batch_op.create_check_constraint(
                "ck_usuarios_papel_conta",
                "papel_conta IN ('desenvolvedor', 'cliente', 'gerente')",
            )
    else:
        op.add_column(
            "usuarios",
            sa.Column(
                "papel_conta",
                sa.String(length=20),
                nullable=False,
                server_default="desenvolvedor",
            ),
        )
        op.create_check_constraint(
            "ck_usuarios_papel_conta",
            "usuarios",
            "papel_conta IN ('desenvolvedor', 'cliente', 'gerente')",
        )


def downgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("usuarios") as batch_op:
            batch_op.drop_constraint("ck_usuarios_papel_conta", type_="check")
            batch_op.drop_column("papel_conta")
    else:
        op.drop_constraint("ck_usuarios_papel_conta", "usuarios", type_="check")
        op.drop_column("usuarios", "papel_conta")
